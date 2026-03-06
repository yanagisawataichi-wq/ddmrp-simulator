import sys
import sysconfig
import os
import site

scripts_dir = sysconfig.get_path('scripts')
user_base_scripts = os.path.join(sys.base_prefix, 'Scripts')
# Python user scripts path is usually in Roaming\Python\PythonXX\Scripts
user_site_scripts = os.path.join(site.getuserbase(), 'Scripts')
local_appdata_scripts = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Python', f'Python{sys.version_info.major}{sys.version_info.minor}', 'Scripts')

# Adding possible paths
paths_to_check = [
    scripts_dir,
    user_base_scripts,
    user_site_scripts,
    local_appdata_scripts,
    os.path.join(os.path.dirname(sys.executable), 'Scripts'),
]
# Remove duplicates
paths_to_check = list(dict.fromkeys(paths_to_check))

found = False
for p in paths_to_check:
    exe_path = os.path.join(p, 'streamlit.exe')
    if os.path.exists(exe_path):
        print(f"FOUND_STREAMLIT_DIR:{p}")
        found = True
        break

if not found:
    print("STREAMLIT_NOT_FOUND_IN_COMMON_PATHS")
