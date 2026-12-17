# MediFlow Access Control

MediFlow implements server-side role-based access control using Flask-Login
and route-level authorization decorators.

## Staff roles

| Capability | Admin | Receptionist | Doctor | Billing |
|---|---:|---:|---:|---:|
| View clinical dashboard and records | Yes | Yes | Yes | No |
| View patients | Yes | Yes | Yes | No |
| Add or edit patients | Yes | Yes | No | No |
| Archive or restore patients | Yes | Yes | No | No |
| View doctors | Yes | Yes | Yes | No |
| Add, deactivate or reactivate doctors | Yes | Yes | No | No |
| View appointments | Yes | Yes | Yes | No |
| Create appointments | Yes | Yes | No | No |
| Update appointment status | Yes | Yes | Yes | No |
| Access billing and invoices | Yes | No | No | Yes |
| Record invoice payments | Yes | No | No | Yes |
| Manage service catalogue | Yes | No | No | No |
| Manage staff accounts | Yes | No | No | No |

## Authorization implementation

- `roles_required()` enforces permissions on the server.
- Clinical access is restricted to admin, receptionist and doctor roles.
- Clinical management is restricted to admin and receptionist roles.
- Billing access is restricted to admin and billing roles.
- Service catalogue and staff account administration are admin-only.
- Inactive user accounts cannot successfully log in.
- The last active administrator cannot be deactivated.
- Users cannot deactivate their own account through staff management.

## Administrator password management

MediFlow provides administrator-only password management:

- An administrator can change their own password from the **Change password** page.
- Changing your own password requires the current password, a new password of at least 12 characters, and confirmation of the new password.
- After changing their own password, the administrator is logged out and must sign in again.
- An administrator can reset another staff member's password from staff account management.
- Staff password resets require a new password of at least 12 characters and confirmation.
- An administrator cannot use the staff reset action to reset their own password; they must use the **Change password** page.
- Password changes, staff password resets, and account activation changes invalidate existing sessions for the affected account. The affected user must sign in again.

MediFlow stores password hashes, not recoverable plaintext passwords. If a user forgets a password, an administrator must reset it; the original password cannot be retrieved.

## Creating the first administrator

For a new database without an administrator, run:

    flask --app run.py create-admin

For Docker Compose:

    docker compose exec app flask --app run.py create-admin

The command interactively prompts for a username and password. Password
input is hidden and must contain at least 12 characters. Duplicate
usernames are rejected, but the command does not prevent creating multiple
administrator accounts. Create additional administrators only when needed.

## Security limitations

MediFlow is a portfolio and learning application, not a certified
healthcare platform. Role-based access control does not establish
HIPAA, DPDP or other regulatory compliance.

The application does not provide a comprehensive audit trail, formal
privacy controls, independent security certification or production-grade
identity management.

Do not use real patient records or expose this application publicly as
a production hospital system.
