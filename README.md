# KidsCam firmware patcher

This offline Python tool fixes three microSD bugs in firmware `SBY-P142-H9-251211`
for the **Hangrui H9** instant-print camera. It patches a copy of your SPI flash dump
and leaves the original intact.

This repository contains no firmware, boot ROM, camera assets or SD images.

**Tested in the Unicorn-based camera emulator.** Physical hardware testing is still pending.
Keep a verified backup. The output is a full 4 MiB SPI image. Do not use it as an SD-card update.

## Quick start

Use Python 3.9 or newer. The script uses only the standard library.
Run these commands from the directory containing `patch.py`, replacing the paths with your own.

```sh
python3 patch.py --check ../camera.bin
python3 patch.py ../camera.bin ../camera-patched.bin
python3 patch.py --check ../camera-patched.bin
```

On Windows you can use `py -3` in place of `python3`.

The first command checks the input locally. The second applies all three fixes,
verifies the result in memory, creates a new file and reads it back.
The last command identifies the resulting image. Existing files are never overwritten.
The script does not connect to a camera, access a flash programmer or upload anything.

## Compatibility

The reference camera matches this [Hangrui instant-print camera on Amazon.de](https://www.amazon.de/dp/B0F2HKNVZN/)
(ASIN `B0F2HKNVZN`). [Retailer specifications for that ASIN](https://www.ubuy.kr/en/productde/R3IL005KK-hangrui-children-s-camera-instant-camera-14mp-instant-camera-children-with-32g-card-printing-paper-1080p-camera-children-instant-print)
list the model as **H9**. You can find the firmware version in the camera's settings menu.

Only the exact **4,194,304-byte** original image below is supported. Even if the
model and firmware version match, saved settings or artwork can change the
full-image digest. Run `--check` on your dump first. If the digest differs,
the tool stops without creating an output.

| Image | SHA-256 |
| --- | --- |
| Original | `d9dfe9f667a07fc69e3347043140613ac5cf04b26126de07a312a417a5adab03` |
| Patched | `378241aab450e40d62e20e174d1d9db29221a96085b31d885f1dba5ddeb4d3f4` |

## What changes

The patch stores **85 replacement bytes** at absolute file offsets. The SPI header,
resources and settings remain unchanged.

| Fix | Effect |
| --- | --- |
| Photo capture | Prevents a division by zero in storage statistics on 512-byte clusters. This lets the firmware close the JPEG and synchronize the filesystem. |
| FAT mirroring | Writes the second FAT after a successful primary write on volumes with two copies and mirroring enabled. Respects the FAT32 active-table setting. |
| FAT32 free space | Prevents a stale 64-sector cache block from overwriting the FSInfo counter. Cards with either edge of the first FAT off a 64-sector boundary use direct sector I/O, which can increase the number of I/O requests. |

The patch affects future writes. It does not repair existing filesystem damage.
The cache change replaces two mount diagnostics. Performance and other camera modes
on physical hardware remain unverified.

## Verification

Run the tests without a camera or firmware file.

```sh
python3 -m unittest -v
```

The tests use synthetic data and temporary files. In separate emulator tests,
three consecutive JPEGs on FAT32 with 512-byte clusters reopened byte-for-byte
after a restart. The two FATs matched and the FSInfo count agreed with a direct
count of free clusters after each photo. Additional checks covered FAT16, FAT32 with one FAT and FAT32
with an explicitly selected active FAT.

## License

[MIT](LICENSE) covers this tool and its documentation. The camera firmware and
other vendor content are outside the scope of this license. Please keep dumps,
patched images and private device data out of issues and pull requests.
