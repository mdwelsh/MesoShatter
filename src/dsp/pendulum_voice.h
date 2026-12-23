// Ported from MesoTyphoon. See LICENSE.MesoTyphoon for the MIT license.
#ifndef MESOSHATTER_DSP_PENDULUM_VOICE_H_
#define MESOSHATTER_DSP_PENDULUM_VOICE_H_

#include <cmath>
#include <algorithm>
#include "low_pass_gate.h"

namespace mesoshatter {

class PendulumVoice {
 public:
  void Reset() {
    std::fill(history, history + 2 * kFilterSize, 0.f);
    writeIndex = 0;
    phase = drivePhase = angle = velocity = dc = 0.f;
    cycles = 0;
    initialized = false;
    filter = {};
  }

  void Configure(float pitch, const float* controls) {
    const float shape = controls[Shape];
    const float frequency = 261.625565f * std::exp2(pitch / 12.f);
    phaseStep = kTau * frequency / (2.f * kSampleRate);
    // A bipolar quadratic taper gives fine detune control around noon.
    const float centeredAnimate = 2.f * controls[Animate] - 1.f;
    const float detuneCents = 100.f * centeredAnimate * std::abs(centeredAnimate);
    const float ratio = ratios[Choice(controls[Interval], Intervals)];
    const float step = phaseStep * ratio * std::exp2(detuneCents / 1200.f);
    // Bound midpoint steps at the original C8 + 100 cents limit. Only the
    // driven system needs a second integration step for very high ratios.
    doubleStep = step > 0.44f;
    drivePhaseStep = doubleStep ? std::min(step, kTau / 8.f) * 0.5f : step;
    gravity = 3.3f * controls[Gravity];
    // Ramp the audio mix and waveshaper controls over each millisecond.
    // Interpolate normalized weights so changing sub levels preserves headroom.
    const float norm = 1.f / (1.f + controls[Sub1] + controls[Sub2]);
    mainLevel.Set(norm, initialized);
    sub1.Set(controls[Sub1] * norm, initialized);
    sub2.Set(controls[Sub2] * norm, initialized);
    bias.Set(2.f * controls[Symmetry] - 1.f, initialized);
    mix.Set(controls[Mix], initialized);
    chaosAmount.Set(controls[Chaos], initialized);
    drive.Set(1.f + 4.f * controls[Fold], initialized);
    secondHarmonicMix.Set(0.65f * shape, initialized);
    initialized = true;
    rampFrame = 0;
    filter.Configure(controls[Cutoff], controls[Resonance], controls[EnvDepth], controls[Tracking], pitch);
    force = 0.75f + 1.15f * shapeToDrive(shape);
  }

  // Both outputs receive the exact same sample from the shared ADSR.
  float Next(float gain) {
    if (rampFrame < 32) ++rampFrame;
    const float main = mainLevel.At(rampFrame), lo = sub1.At(rampFrame), low = sub2.At(rampFrame);
    const float harmonics = secondHarmonicMix.At(rampFrame), chaos = chaosAmount.At(rampFrame);
    const float gainIn = drive.At(rampFrame), offset = bias.At(rampFrame), blend = mix.At(rampFrame);
    float oversampled[2];
    for (float& sample : oversampled) {
      const float carrier = Sine(phase);

      // Divide the keyed phase, not the chaotic drive. Maintain parity even
      // when a sub is muted so turning it up never restarts its phase.
      float subs = 0.f;
      if (lo > 0.f) subs += lo * Sine((phase + kTau * (cycles & 1)) * 0.5f);
      if (low > 0.f) subs += low * Sine((phase + kTau * cycles) * 0.25f);
      StepPendulum();
      if (doubleStep) StepPendulum();
      phase += phaseStep;
      if (phase >= kTau) {
        phase -= kTau;
        cycles = (cycles + 1) & 3;
      }

      // Shape also changes the pendulum's harmonic balance in regions where
      // its motion locks to the carrier and becomes periodic again.
      const float fundamental = Sine(angle);
      const float secondHarmonic = 2.f * fundamental * Sine(angle + kTau / 4.f);
      const float pendulum = fundamental + harmonics * (secondHarmonic - fundamental);
      const float signal = main * (carrier + chaos * (pendulum - carrier)) + subs;
      // Bias the wet path only. Mix before decimation to keep paths aligned.
      const float driven = signal * gainIn + offset - 1.f;
      const int period = static_cast<int>((driven + 10.f) * 0.25f);
      const float wet = 1.f - std::abs(driven + 8.f - 4.f * period);
      sample = blend == 1.f ? wet : signal + blend * (wet - signal);
    }
    const float signal = Decimate(oversampled);
    dc += kDcCoefficient * (signal - dc);
    // Leave headroom for overshoot from the decimation filter.
    return 0.7f * gain * filter.Next(signal - dc, gain);
  }

 private:
  static constexpr float kTau = 6.28318530718f;
  static constexpr float kSampleRate = 32000.f;
  static constexpr float kDcCoefficient = kTau * 8.f / kSampleRate;

  static constexpr int kFilterSize = 24;

  static float WrapAngle(float angle) {
    if (angle > kTau / 2.f) {
      return angle - kTau;
    }
    if (angle < -kTau / 2.f) {
      return angle + kTau;
    }
    return angle;
  }

  static float Sine(float angle) {
    float x = WrapAngle(angle);
    // Reduce to the central half wave, then evaluate through x^9.
    if (std::abs(x) > kTau / 4.f) {
      x = std::copysign(kTau / 2.f, x) - x;
    }
    const float x2 = x * x;
    return x * (1.f + x2 * (-1.f / 6.f + x2 * (1.f / 120.f
        + x2 * (-1.f / 5040.f + x2 / 362880.f))));
  }

  float Decimate(const float* samples) {
    // Symmetric Blackman-Harris windowed sinc, cutoff 0.225 at 64 kHz.
    // This matches the 24-tap decimator used by the original Rack voice.
    static constexpr float kernel[kFilterSize / 2] = {
      -8.6773804521e-07f, 3.0135042759e-05f, 1.8702691993e-04f,
      -4.8691873629e-04f, -2.5174289526e-03f, 1.5611129545e-03f,
      1.4408544245e-02f, 2.2349021012e-03f, -5.1448334211e-02f,
      -3.7074323729e-02f, 1.6410115707e-01f, 4.0900522109e-01f,
    };
    for (int i = 0; i < 2; ++i) {
      history[writeIndex + i] = history[writeIndex + i + kFilterSize] = samples[i];
    }
    writeIndex += 2;
    if (writeIndex == kFilterSize) {
      writeIndex = 0;
    }
    const float* window = &history[writeIndex];
    float output = 0.f;
    for (int i = 0; i < kFilterSize / 2; ++i) {
      output += kernel[i] * (window[i] + window[kFilterSize - 1 - i]);
    }
    return output;
  }

  static float shapeToDrive(float shape) {
    // Local taper centered between the repeating and irregular regimes.
    // The slope is 0.2 at the center and rejoins the linear curve smoothly.
    constexpr float center = 0.725f;
    constexpr float radius = 0.22f;
    const float distance = shape - center;
    const float x = distance / radius;
    if (std::abs(x) >= 1.f) {
      return shape;
    }
    const float window = 1.f - x * x;
    return shape - 0.8f * distance * window * window;
  }

  static float advancePhase(float phase, float step) {
    phase += step;
    return phase >= kTau ? phase - kTau : phase;
  }

  void StepPendulum() {
    const float halfStep = 0.5f * drivePhaseStep;
    const float midAngle = angle + halfStep * velocity;
    const float midVelocity = velocity + halfStep * acceleration(angle, velocity, Sine(drivePhase));
    velocity += drivePhaseStep * acceleration(midAngle, midVelocity, Sine(drivePhase + halfStep));
    angle = WrapAngle(angle + drivePhaseStep * midVelocity);
    drivePhase = advancePhase(drivePhase, drivePhaseStep);
  }

  float acceleration(float position, float speed, float excitation) const {
    return force * excitation - 0.28f * speed - gravity * Sine(position);
  }

  LowPassGate filter;
  unsigned cycles = 0;
  bool doubleStep = false;
  float gravity = 1.65f;
  struct RampValue {
    float start = 0, target = 0;
    void Set(float next, bool initialized) {
      start = initialized ? target : next;
      target = next;
    }
    float At(float frame) const { return start + (target - start) * (frame / 32.f); }
  };
  bool initialized = false;
  int rampFrame = 0;
  RampValue mainLevel, sub1, sub2, bias, mix, chaosAmount, drive, secondHarmonicMix;

  float history[2 * kFilterSize];
  int writeIndex;
  float phase = 0.f;
  float drivePhase = 0.f;
  float angle = 0.f;
  float velocity = 0.f;
  float dc = 0.f;
  float phaseStep = 0.f;
  float drivePhaseStep = 0.f;
  float force = 0.f;
};

}  // namespace mesoshatter

#endif  // MESOSHATTER_DSP_PENDULUM_VOICE_H_
