# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["keyring==25.7.0", "requests==2.34.2", "python-dotenv==1.2.4"]
# ///
"""Private DigiKey MyLists v1 sync for one MesoShatter THT-A. No delete or cart operations."""
import argparse
import csv
from datetime import datetime, timezone
import fcntl
import re
import sys

import requests

from digikey import ALTERNATES, BOM, BUILD, credentials
from digikey_auth import token

URL = 'https://api.digikey.com/mylists/v1/lists'
NAME = 'meso-shatter.csv'  # Existing THT-A list in MyLists; do not upload a second copy.
SETTINGS = dict(Visibility='Private', PackagePreference='EnteredPartNumber',
                AutoCorrectQuantities=False, AttritionEnabled=False, AutoPopulateCref=False)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def desired():
    """Accept only a recent, complete quote for the exact project purchasing scenario."""
    source = read_csv(BOM)
    quotes = read_csv(BUILD / 'bom-check-alternates.csv')
    upload = read_csv(BUILD / 'bom-upload-alternates.csv')
    if not source or len(source) != len(quotes) or len(source) != len(upload):
        raise RuntimeError('Incomplete BOM. Recheck stock before syncing.')
    parts = {}
    for row, quote, sku in zip(source, quotes, upload):
        key = row['Manufacturer Part Number']
        mpn = ALTERNATES.get(key, key)
        qty = int(row['Quantity'])
        ref = row['Customer Reference']
        number = quote['DigiKey Part Number']
        age = datetime.now(timezone.utc) - datetime.fromisoformat(quote['Checked UTC'])
        if not (0 <= age.total_seconds() < 900 and quote['Status'] == 'Available'
                and 0 < int(quote['MOQ']) <= qty <= int(quote['Stock']) and float(quote['Unit USD']) > 0
                and number and ref and key not in parts and quote['Manufacturer Part Number'] == mpn
                and quote['Quantity'] == str(qty) and quote['Customer Reference'] == ref
                and all(sku[k] == quote[k] for k in ('Manufacturer Part Number', 'Customer Reference',
                                                      'DigiKey Part Number', 'Quantity'))):
            raise RuntimeError('Stale, unavailable or mismatched BOM. Run make digikey-alternates.')
        parts[key] = dict(RequestedPartNumber=number, CustomerReference=ref,
                          SelectedQuantityIndex=0, Quantities=[dict(Quantity=qty)])
    return parts


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', value):
        raise RuntimeError('Unexpected MyLists identifier.')
    return value


class MyLists:
    def __init__(self):
        self.headers = {'Authorization': 'Bearer ' + token(), 'X-DIGIKEY-Client-Id': credentials()[0]}

    def request(self, method, path='', **kwargs):
        response = requests.request(method, URL + path, headers=self.headers, timeout=25,
                                    allow_redirects=False, **kwargs)
        if response.status_code not in (200, 201, 204):
            hint = ' Check production MyLists enrollment and user consent.' if response.status_code in (401, 403) else ''
            raise RuntimeError(f'MyLists {method} HTTP {response.status_code}.{hint} Reread before retrying.')
        if response.status_code != 204:
            return response.json()

    def find(self):
        found = []
        start = 0
        while True:
            page = self.request('GET', params=dict(startIndex=start, limit=50))
            found.extend(row for row in page if row['ListName'].strip().casefold() == NAME.casefold())
            if len(page) < 50:
                break
            start += len(page)
            if start >= 10000:
                raise RuntimeError('Incomplete list search. No changes made.')
        if len(found) > 1 or (found and found[0]['ListName'] != NAME):
            raise RuntimeError('Ambiguous list name. No changes made.')
        return identifier(found[0]['Id']) if found else None

    def read(self, list_id, *, for_write=True):
        path = '/' + identifier(list_id)
        meta = self.request('GET', path)
        settings = meta['ListSettings']
        if (meta['Id'] != list_id or meta['ListName'] != NAME or settings.get('AttritionEnabled')
                or settings.get('AutoCorrectQuantities')):
            raise RuntimeError('List identity or quantity settings conflict. Stopping.')
        # Production returns camelCase enum values, unlike the Swagger examples.
        if not meta['CanEdit'] or settings['Visibility'].casefold() != 'private':
            if for_write:
                raise RuntimeError('Writes require an editable, private list. No permissions changed.')
            print('Read-only comparison: list is not private or not editable. Writes blocked.')
        page = self.request('GET', path + '/parts', params=dict(startIndex=0, limit=100, assemblies=1))
        rows = page['PartsList'] or []
        if len(rows) != page['TotalParts'] or len(rows) != meta['TotalParts']:
            raise RuntimeError('Incomplete or changing list; refusing to guess at missing parts.')
        return rows


def selected_pack(quantity):
    # DigiKey can report a 5,000-piece tape-box SKU on the line itself even
    # when MyLists has selected a small cut-tape quantity and a different SKU.
    index = quantity.get('SelectedPackOptionIndex')
    options = quantity.get('PackOptions') or []
    if (type(index) is not int or not 0 <= index < len(options)
            or quantity.get('SelectedSubPackOptionIndex', -1) != -1):
        raise RuntimeError('Ambiguous package selection. Review the saved line before syncing.')
    pack = options[index]
    if not pack.get('DigiKeyPartNumber') or pack.get('Quantity') != quantity['QuantityRequested']:
        raise RuntimeError('Missing SKU or unexpected package quantity. Review before syncing.')
    return pack


def changes(wanted, rows):
    # Sockets and their ICs share designators. Key by the MPN family, never just the reference.
    aliases = {alt: orig for orig, alt in ALTERNATES.items()}
    pending = wanted.copy()
    updates = []
    for row in rows:
        mpn = row['ManufacturerPartNumber']
        key = aliases.get(mpn, mpn)
        part = pending.pop(key, None)
        quantities = row['Quantities']
        if (not part or row['CustomerReference'] != part['CustomerReference'] or len(quantities) != 1
                or row.get('Attrition') or row.get('SelectedQuantityIndex', 0) != 0):
            raise RuntimeError('Unexpected, duplicate or manually modified line. Review before syncing.')
        qty = part['Quantities'][0]['Quantity']
        pack = selected_pack(quantities[0])
        inactive = quantities[0].get('IsInactive')
        if inactive:
            print(f'{key}: MyLists flags the saved quantity inactive. Review before checkout.')
        if (mpn == ALTERNATES.get(key, key) and pack['DigiKeyPartNumber'] == part['RequestedPartNumber']
                and quantities[0]['QuantityRequested'] == qty and quantities[0].get('CalculatedQuantity', qty) == qty):
            continue
        if inactive or (row.get('Flags') or {}).get('IsEditable') is False:
            raise RuntimeError('Cannot automatically change an inactive or locked line.')
        if (row.get('Notes') or row.get('ReferenceDesignator') or row.get('AlternateParts')
                or quantities[0].get('TargetPrice')):
            raise RuntimeError('Updating this part could overwrite custom fields. Stopping.')
        updates.append(dict(part, UniqueId=identifier(row['UniqueId'])))
    return list(pending.values()), updates


def sync(api, wanted, apply=False):
    list_id = api.find()
    before = api.read(list_id, for_write=apply) if list_id else []
    adds, updates = changes(wanted, before)
    print(f'{NAME}: {"existing" if list_id else "new private list"}; {len(adds)} additions, {len(updates)} updates.')
    for part in adds + updates:
        action = 'Update' if 'UniqueId' in part else 'Add'
        print(action, part['RequestedPartNumber'], 'x', part['Quantities'][0]['Quantity'], part['CustomerReference'])
    if not apply or not (adds or updates):
        return
    if not list_id:
        list_id = identifier(api.request('POST', json=dict(ListName=NAME, Source='external', ListSettings=SETTINGS)))
    if api.read(list_id) != before:
        raise RuntimeError('List changed during planning. Rerun plan.')
    path = '/' + list_id + '/parts'
    for update in updates:
        api.request('PUT', path + '/' + update['UniqueId'], json=update)
    if adds:
        api.request('POST', path, json=adds)
    if any(changes(wanted, api.read(list_id))):
        raise RuntimeError('MyLists readback differs from the BOM. Check plan before retrying.')
    print(f'Verified {len(wanted)} saved SKUs, quantities and references.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'preview', 'plan', 'apply'])
    action = parser.parse_args().action
    if action == 'status':
        print('MyLists authorized;', NAME, 'found.' if MyLists().find() else 'not found.')
        return
    BUILD.mkdir(parents=True, exist_ok=True)
    with (BUILD / 'sync.lock').open('a') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        wanted = desired()
        if action == 'preview':
            print(f'{NAME}: {len(wanted)} SKUs, {sum(p["Quantities"][0]["Quantity"] for p in wanted.values())} pieces. Local only.')
        else:
            sync(MyLists(), wanted, apply=action == 'apply')


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except FileNotFoundError:
        sys.exit('Missing BOM or complete quote. Run make digikey-alternates.')
    except Exception as exc:
        sys.exit(f'MyLists stopped ({type(exc).__name__}). Reread the list before retrying any writes.')
