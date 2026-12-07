# Tiered access demo

A small Flask app with three roles (public, private, admin) and entirely fake data.
It demonstrates server-side access control: the rules are enforced by the server,
not just hidden in an interface. It mirrors the access model of a real membership
app I built and maintain, using made-up people instead of real member data.

## Run it

    pip install -r requirements.txt
    pytest

Run both commands from the folder that contains `app.py` and `test_access.py`.
To start the app itself: `python app.py`.

## What it shows

- `require_role()` in `app.py` protects each route. It returns **401** when nobody
  is logged in and **403** when someone is logged in with a role that is not allowed.
- 16 automated tests (pytest) check each role against each kind of route.

## Design decisions

- **Roles are looked up on every request**, from the database, not stored in the login
  session. A role change or a demotion takes effect on the very next request.
- **The check runs inside the wrapper, not the decorator.** The decorator runs once
  at startup, with no request to inspect. The wrapper runs on every request.
- **Public accounts get an allowlist of fields.** Fields like `notes` never leave the
  server for them, even though a page might never display them.
- **A public account gets 404 for records it may not see**, the same answer as for a
  record that does not exist, so it cannot learn who is in the database.
- **401 means "not logged in." 403 means "logged in, but not allowed."**
- **Unknown roles are refused.** A role that is not in a route's allowed list gets 403.

## What the tests cover

- Anonymous requests get 401 on every protected route.
- A wrong password gets 401.
- The public role sees only historical members, only the allowlisted fields, and
  never `notes`.
- A hidden record and a missing record both return 404 for the public role.
- The private (board) role can read all members but cannot edit or change roles.
- The admin role can edit members and change roles; invalid roles are rejected.
- A demoted admin loses access on the next request.

## Known limitation, and what I would do next

`require_role()` only protects routes that use it. A new route added without
`@require_role` would be open to anyone, because nothing forces the decorator to
be used. Two ways to close that gap:

1. A test that loops over every route in the app and fails if an unauthenticated
   request is not refused, except for a short list of public routes like `/login`.
2. A check that runs before every request and denies by default, with an explicit
   list of public routes.

## How it was built

The app skeleton and the tests were generated with Claude as a learning exercise. I
wrote the `require_role()` access check myself and worked through the 401 versus 403
logic, and I verified the behaviour by running the full test suite.

## Fake demo accounts

| User  | Password        | Role    |
|-------|-----------------|---------|
| pat   | pat-demo-pass   | public  |
| blake | blake-demo-pass | private |
| alex  | alex-demo-pass  | admin   |

All names, notes, and passwords are made up. Never reuse them anywhere real.
