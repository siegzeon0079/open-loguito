# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `0.1.x` | Yes |

## Security Model & Hardening

### Archive & Stream Bounds (`open_zba.limits`)
All archive and serialization parsing enforces strict upper bounds aligned with sibling repos (`open-ab`, `open-awl`, `open-zap`, `open-smc2`):
- `MAX_DECOMPRESSED_BYTES = 128 MiB` per member or compressed stream
- `MAX_ZIP_TOTAL_BYTES = 256 MiB` cumulative per archive
- `MAX_ZIP_MEMBERS = 10,000`
- `MAX_ZIP_DEPTH = 3`
- JavaSer v5 bounds: `MAX_JSER_OBJECTS`, `MAX_JSER_ARRAY_LEN`, `MAX_JSER_DEPTH`, `MAX_JSER_STRING_BYTES`

### Encrypted Archives (`OA004`)
`open-loguito` is a read-only clean-room inspector. It contains **no vendor decryption keys**. Extended LOGO!Soft Comfort v8.4/v9.0 archives starting with `0x77 0x71` are never decrypted past offset 119; only the cleartext `(major, minor)` version header is extracted and an `OA004` warning is emitted.

### Mandatory Credential Redaction (`open_zba.redact`)
Password and upload-secret fields (`EmailSetting.password`, `DrawingProperties.fPassword`, `WiringDiagram.fPassword`, `Modular0.uploadPsw`) are never emitted in raw or hashed form. All outputs redact them to `<set>` or `<none>`.

### Safe XML Parsing (`open_zba.xml_io`)
XML payloads (`.lma`, `.lnp`/`.mnp` project manifests) are parsed with Python stdlib `xml.etree.ElementTree` and explicitly reject `<!DOCTYPE` and `<!ENTITY` declarations.
