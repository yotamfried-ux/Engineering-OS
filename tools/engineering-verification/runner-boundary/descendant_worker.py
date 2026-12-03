"""A fixed, harmless process tree for the host timeout observation."""

import subprocess
import sys
import time


def main():
    role = sys.argv[1]
    if role == "grandchild":
        print("EOS_DESCENDANT_TREE_READY", flush=True)
    else:
        child_role = {"parent": "child", "child": "grandchild"}[role]
        subprocess.Popen([sys.executable, "-IB", __file__, child_role], start_new_session=True)
    time.sleep(20)


if __name__ == "__main__":
    main()
