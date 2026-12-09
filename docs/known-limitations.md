# TumorTwin 4D — Known Limitations

1. **Research & Demonstration Prototype:** Not a clinically validated or FDA/CE-cleared medical device. Must not be used for clinical diagnosis or surgical decision-making.
2. **Host Python Version:** Development environment runs Python 3.13.7 rather than Python 3.11; backend dependencies are pinned to Python 3.13-compatible stable releases.
3. **Phase 1 Scope:** AI inference models, actual DICOM/NIfTI slice rendering, and simulated ultrasound frame playback are not yet implemented in Phase 1 (foundation only).
4. **CPU Execution:** No CUDA assumption; future AI inference must gracefully support CPU execution with documented latency expectations.
5. **Simulated Ultrasound:** No physical ultrasound probe or OEM SDK hardware is connected.
