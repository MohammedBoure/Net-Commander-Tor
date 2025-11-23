# cli/__main__.py
from .commander import NetCommanderShell
import sys

if __name__ == '__main__':
    try:
        NetCommanderShell().cmdloop()
    except KeyboardInterrupt:
        sys.exit()