from core.utils import calculateSHA256, join_paths, path_exist
import asyncio
import pathlib

PATH_DIR_RACINE = pathlib.Path(__file__).parent.resolve()
async def main():
    path = join_paths(PATH_DIR_RACINE, "main.py")

    if not path_exist(path):
        print(f"Path '{path}' does not exist.")
        return
    sha256 = await calculateSHA256(path)
    print(sha256)

asyncio.run(main())