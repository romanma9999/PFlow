"""Review project settings or prepare draft answers without writing project files."""
import sys

sys.dont_write_bytecode = True

from settings_menu import launch

if __name__ == "__main__":
    sys.exit(launch("rinitproject", sys.argv[1:]))
