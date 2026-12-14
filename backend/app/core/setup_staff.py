"""Set/reset the local staff password without putting it in shell history or source."""
import getpass
from app.core.security import configure_password, security_path


def main():
    print('DineFlow local staff access. Stop the backend before setting/resetting the password.')
    print('Use 12–256 characters. Input is hidden; do not paste it into chat or source code.')
    password = getpass.getpass('New staff password: ')
    confirm = getpass.getpass('Confirm password: ')
    if password != confirm:
        raise SystemExit('Passwords did not match. Nothing changed.')
    try:
        configure_password(password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print('Staff password saved as a salted scrypt hash in your private local security file.')
    print('Restart the backend. Keep this file private:', security_path())


if __name__ == '__main__':
    main()
