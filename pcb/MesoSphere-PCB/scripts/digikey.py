# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["fastmcp==2.14.7", "requests==2.34.2", "python-dotenv==1.2.4"]
# ///
"""Repo-local DigiKey catalog MCP server, CLI and read-only THT-A BOM check."""
import argparse
import asyncio
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
import time
from types import ModuleType
from urllib.parse import quote
import warnings

from dotenv import dotenv_values
import requests

PCB = Path(__file__).resolve().parents[1]
ROOT = PCB.parents[1]
BUILD = ROOT / 'build' / 'digikey'
BOM = PCB / 'through-hole' / 'bom-digikey.csv'
# A separate, explicitly requested purchasing scenario. Never edit the design BOM.
ALTERNATES = {
    'MFR-25FBF52-100K': 'MFR-25FTE52-100K',  # same 1% axial parts in cut tape
    'MFR-25FBF52-1K': 'MFR-25FTE52-1K',
    'TL072CP': 'TL072IP',  # TI industrial-temperature PDIP-8, not SOIC
}
REV = 'b2e26b95a06c288c4ed7842ae77b97413e535058'
SHA256 = 'ce713fec156ad0e676dff4374fc92619d0d81e582b0681084c1172529b10dbc9'
URL = f'https://raw.githubusercontent.com/bengineer19/digikey_mcp/{REV}/digikey_mcp_server.py'


def upstream():
    """Cache only the public source. Never execute an unchecked download or cache entry."""
    path = BUILD / f'digikey_mcp_server-{REV}.py'
    if path.exists():
        raw = path.read_bytes()
    else:
        response = requests.get(URL, timeout=25)
        response.raise_for_status()
        raw = response.content
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise RuntimeError(f'Unexpected DigiKey MCP source checksum. Inspect {path} before retrying.')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return raw.decode()


def credentials():
    # Parse literal assignments only. Do not execute shell commands in .envrc,
    # expand variables, create another secrets file, or export generic CLIENT_*.
    config = dotenv_values(ROOT / '.envrc', interpolate=False)
    keys = ('DIGIKEY_CLIENT_ID', 'DIGIKEY_CLIENT_SECRET')
    values = [os.getenv(key) or config.get(key) for key in keys]
    if not all(values):
        raise RuntimeError('Set DIGIKEY_CLIENT_ID and DIGIKEY_CLIENT_SECRET in the environment or repo-root .envrc.')
    return values


class DigiKeySession(requests.Session):
    """Bound all requests, including startup OAuth. Never follow a credential-bearing redirect."""
    expires = 0

    def request(self, method, url, **kwargs):
        if not url.startswith('https://api.digikey.com/'):
            raise RuntimeError('Unexpected DigiKey API origin')
        response = super().request(method, url, **dict(kwargs, timeout=25, allow_redirects=False))
        if response.status_code != 200:
            endpoint = 'OAuth' if url.endswith('/token') else 'Product Search'
            raise RuntimeError(f'DigiKey {endpoint} HTTP {response.status_code}')
        if url.endswith('/token'):
            self.expires = time.monotonic() + int(response.json().get('expires_in', 600)) - 60
        return response


def server():
    # The pinned upstream is a standalone script, not an installable package.
    # Adapt its configuration before it requests an OAuth token at import time.
    src = upstream()
    client_id, secret = credentials()
    mod = ModuleType('digikey_mcp_server')
    mod.session = DigiKeySession()
    mod.CLIENT_ID, mod.CLIENT_SECRET = client_id, secret
    mod.quote = quote
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger(mod.__name__).disabled = True  # upstream logs part of the ID and error bodies
    # Do not call load_dotenv() or use the upstream inverted USE_SANDBOX flag.
    start = src.index('# Load environment variables')
    end = src.index('# DigiKey OAuth2 token endpoint')
    src = src[:start] + 'USE_SANDBOX = False\nrequests = session\n' + src[end:]
    # The upstream pricing path is not a v4 endpoint. Encode MPNs like MCP6004-I/P.
    src = src.replace('/productpricing"', '/pricingbyquantity/{requested_quantity}"')
    src = src.replace('/{product_number}/', "/{quote(product_number, safe='')}/")
    with warnings.catch_warnings():
        from authlib.deprecate import AuthlibDeprecationWarning
        warnings.simplefilter('ignore', AuthlibDeprecationWarning)
        exec(compile(src, 'digikey_mcp_server.py', 'exec'), mod.__dict__)
    original = mod._get_headers

    def headers(customer_id='0'):
        if time.monotonic() >= mod.session.expires:
            mod.access_token = mod.get_access_token()
        return original(customer_id)

    mod._get_headers = headers
    return mod.mcp


def choose(data, mpn, qty):
    """Only quote exact MPNs; never silently switch IC packages or round quantities up."""
    matches = [p for p in (data.get('ExactMatches') or []) + (data.get('Products') or [])
               if p.get('ManufacturerProductNumber', '').casefold() == mpn.casefold()]
    if not matches:
        return {'Status': 'No exact match'}
    if len({p['Manufacturer']['Id'] for p in matches}) != 1:
        return {'Status': 'Multiple manufacturers'}
    product = matches[0]
    result = {'Manufacturer': product['Manufacturer']['Name'], 'URL': product.get('ProductUrl', ''),
              'Lifecycle': product.get('ProductStatus', {}).get('Status', '')}
    offers = []
    for v in product.get('ProductVariations', []):
        package = v['PackageType']['Name']
        if v.get('MarketPlace') or 'digi-reel' in package.lower():
            continue
        minimum = v.get('MinimumOrderQuantity') or 1
        stock = v.get('QuantityAvailableforPackageType')
        breaks = [b for b in v.get('StandardPricing', []) if b['BreakQuantity'] <= qty]
        price = Decimal(str(max(breaks, key=lambda b: b['BreakQuantity'])['UnitPrice'])) if breaks else None
        if minimum > qty:
            status = 'MOQ too high'
        elif stock is None:
            status = 'Unknown stock'
        elif stock < qty:
            status = 'Insufficient stock'
        elif price is None:
            status = 'Check price'
        else:
            status = 'Available'
        rank = (minimum > qty, stock is None or stock < qty, price is None, price, minimum)
        offers.append((rank, {'Status': status, 'DigiKey Part Number': v['DigiKeyProductNumber'],
                              'Package': package, 'MOQ': minimum, 'Stock': stock,
                              'Unit USD': price, 'Extended USD': price * qty if status == 'Available' else None}))
    if not offers:
        return dict(result, Status='No direct offer')
    return result | min(offers, key=lambda o: o[0])[1]


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fields, extrasaction='ignore', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


async def check_bom(call, alternates=False):
    with BOM.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    suffix = '-alternates' if alternates else ''
    upload = BUILD / f'bom-upload{suffix}.csv'
    # Don't leave an old upload file looking current if a recheck fails.
    upload.unlink(missing_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    total = Decimal(0)
    available = 0
    for row in rows:
        mpn, qty = row['Manufacturer Part Number'], int(row['Quantity'])
        if alternates and mpn in ALTERNATES:
            print(f'Checking alternate: {mpn} → {ALTERNATES[mpn]}')
            mpn = row['Manufacturer Part Number'] = ALTERNATES[mpn]
        data = await call('keyword_search', {'keywords': mpn, 'limit': 10})
        row.update(choose(data, mpn, qty))
        row['Checked UTC'] = stamp
        if row['Status'] == 'Available':
            total += row['Extended USD']
            available += 1
        else:
            print(f"{mpn}: {row['Status']} (need {qty}, stock {row.get('Stock', '—')})")
        await asyncio.sleep(.25)
    out = BUILD / f'bom-check{suffix}.csv'
    fields = ['Manufacturer Part Number', 'Quantity', 'Customer Reference', 'Status', 'DigiKey Part Number',
              'Manufacturer', 'Package', 'MOQ', 'Stock', 'Unit USD', 'Extended USD', 'Lifecycle', 'URL', 'Checked UTC']
    write_csv(out, fields, rows)
    print(f'{available}/{len(rows)} lines available; in-stock subtotal ${total:.2f} USD before tax and shipping.')
    print(out)
    if rows and available == len(rows):
        write_csv(upload, ['DigiKey Part Number', 'Manufacturer Part Number', 'Quantity', 'Customer Reference'], rows)
        print(upload)


async def run(mcp, args):
    from fastmcp import Client
    async with Client(mcp) as client:
        async def call(tool, params):
            response = await client.call_tool(tool, params, raise_on_error=False)
            if response.is_error:
                raise RuntimeError(f'DigiKey tool {tool} failed. Check Product Search access and API limits.')
            return json.loads(response.content[0].text)

        if args.command == 'bom':
            await check_bom(call, args.alternates)
        elif args.command == 'tools':
            for tool in await client.list_tools():
                print(tool.name)
        else:
            data = await call(args.tool, json.loads(args.arguments))
            print(json.dumps(data, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('serve', help='start stdio MCP for a local client')
    commands.add_parser('tools', help='list the registered tools')
    bom = commands.add_parser('bom', help='check the DigiKey upload CSV at US catalog prices')
    bom.add_argument('--alternates', action='store_true', help='use cut-tape 100k/1k and TL072IP for a separate report')
    tool = commands.add_parser('call', help='run one MCP tool with a JSON object')
    tool.add_argument('tool')
    tool.add_argument('arguments', nargs='?', default='{}')
    args = parser.parse_args()
    mcp = server()
    if args.command == 'serve':
        mcp.run(transport='stdio', show_banner=False)
    else:
        asyncio.run(run(mcp, args))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, requests.RequestException, json.JSONDecodeError) as error:
        sys.exit(str(error))
