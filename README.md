# Tiered access demo

A small Flask app with three roles (public, private, admin) and entirely fake data.
It demonstrates server-side access control: the rules are enforced by the server,
not just hidden in an interface.

## Run it

    pip install -r requirements.txt
    pytest

Put `app.py` and `test_access.py` in the same folder.

## Your task

Write `require_role()` in `app.py` so every test passes. Nothing else needs to change.
Start with `pytest -x` to see one failure at a time.

## Design decisions (already built in)

- **Roles are looked up on every request**, from the database, not stored in the login
  session. A role change takes effect on the very next request.
- **Default deny.** Until `require_role()` is written, every protected route returns 501.
- **Public accounts get an allowlist of fields.** Fields like `notes` never leave the
  server for them, even though a page might never display them.
- **A public account gets 404 for records it may not see**, the same answer as for a
  record that doesn't exist, so it can't learn who is in the database.
- **401 means "not logged in." 403 means "logged in, but not allowed."**

## Fake demo accounts

| User  | Password        | Role    |
|-------|-----------------|---------|
| pat   | pat-demo-pass   | public  |
| blake | blake-demo-pass | private |
| alex  | alex-demo-pass  | admin   |

All names, notes, and passwords are made up. Never reuse them anywhere real.
