"""
CSRF scaffold (`requirements.md` §10).

This API is primarily **token + JSON** (`Authorization` / `X-Volta-Token`) and explicit actor headers,
so browser cookie-based CSRF is not required for the default integration.

If you add cookie sessions later, prefer:
- SameSite=strict (or lax with tight path) session cookies
- Double-submit cookie or synchronizer token for mutating form posts
- Keep mutating JSON on `Authorization: Bearer` without ambient cookies
"""
