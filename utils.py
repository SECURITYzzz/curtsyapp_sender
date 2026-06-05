import os
import sys
from typing import Any


def get_executable_dir() -> str:
    if getattr(sys, 'frozen', False):
        # Running as a PyInstaller executable
        application_path = os.path.dirname(sys.executable)
    else:
        # Running as a regular Python script
        application_path = os.path.dirname(os.path.abspath(__file__))

    return application_path


def get_abspath(relative_path: str) -> str:
    return os.path.join(get_executable_dir(), relative_path)


def create_resource_in_executable_dir(resource_path: str, is_folder: bool = False) -> None:
    executable_dir = get_executable_dir()
    path = os.path.split(resource_path)

    created_path = executable_dir
    for folder in path[:-1]:
        created_path = os.path.join(created_path, folder)
        if not os.path.exists(created_path):
            os.makedirs(created_path)

    if not os.path.exists(os.path.join(created_path, path[-1])):
        if is_folder:
            os.makedirs(os.path.join(created_path, path[-1]))
        else:
            open(os.path.join(created_path, path[-1]), 'w').close()


def safe_get(data: Any, *keys: str | int) -> Any:
    try:
        for key in keys:
            if isinstance(data, (dict, list, tuple)):
                data = data[key]
            else:
                return None
        return data
    except (KeyError, IndexError, TypeError):
        return None
