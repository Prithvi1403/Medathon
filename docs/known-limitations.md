# TumorTwin 4D — Known Limitations

1. **Research & Demonstration Prototype:** Not a clinically validated or FDA/CE-cleared medical device. Must not be used for clinical diagnosis or surgical decision-making.
2. **Host Python Version:** Development environment runs Python 3.13.7 rather than Python 3.11; backend dependencies are pinned to Python 3.13-compatible stable releases.
3. **AI Model Weights:** Both `MONAI-3D-UNet-BraTS` and `PyTorch-2D-UNet-iUS` execute real forward passes on CPU, but no trained clinical BraTS or BraTioUS checkpoints are bundled; inference runs in clearly labelled `untrained_architecture_demo` mode.
4. **CPU Execution:** No CUDA GPU is present (`nvidia-smi` absent); all AI inference runs on CPU (`torch 2.15.0+cpu`).
5. **Simulated Ultrasound & Spatial Mapping:** No physical ultrasound probe or OEM SDK hardware is connected (`ExternalVideoInputAdapter` and `DeviceSDKInputAdapter` are interface stubs). `TT-001` uses independent 2D frames without 3D probe pose, so MRI–ultrasound spatial alignment is marked unavailable and 2D coordinates are never projected onto the 3D Brain Twin.
6. **Public Datasets:** BraTS (Synapse) and BraTioUS (Zenodo) were investigated and documented in `docs/datasets.md` rather than bulk-downloaded; `TT-001` uses synthetic geometric NIfTI phantoms (`SYNTHETIC_DEMO`).
