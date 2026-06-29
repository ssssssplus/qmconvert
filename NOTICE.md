# Notice

This tool vendors and adapts QMC2-related code from Sophomoresty/qmdec
(MIT license): process-memory auth extraction, Tencent TEA key derivation,
MapCipher, and RC4 cipher logic.

Local changes in this project include:

- exact `musicex` footer filename usage for `AIM*.mflac` files;
- a standalone CLI and config/cache layout;
- optional ffmpeg-based transcoding for decoded or regular audio files;
- no cover-art or metadata writing by default.

