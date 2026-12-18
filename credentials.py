"""Create once. Keep these values with the corresponding MySQL volume."""
from secrets import token_hex
import os

with os.fdopen(os.open('credentials.env', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as out:
    print('MYSQL_USER=food', file=out)
    for key in ('MYSQL_PASSWORD', 'MYSQL_ROOT_PASSWORD', 'GRAFANA_PASSWORD'):
        print(key, token_hex(24), sep='=', file=out)
