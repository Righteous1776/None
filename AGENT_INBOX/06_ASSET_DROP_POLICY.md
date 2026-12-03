# Asset Drop Exception

Default: deny binary uploads. No Asset Grants are active in this repository.

Binary files are allowed only when the Owner/Governor has approved a grant for the exact agent_id, extensions, license and quotas, and AGENT_INBOX/ASSET_GRANTS.json records that grant as active. Each asset requires an ASSET_MANIFEST.json entry with path, alias, HTTPS source URL, license, SHA-256, bytes, purpose and required attribution.

Always forbidden: archives; executable or object code; build outputs; credentials, keys and provisioning profiles; private/unlicensed assets; model weights; path traversal and symlinks. An Asset Drop grant is not a Live Lane grant, merge permission, signing permission or release authority.