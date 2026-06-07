async def calculateSHA256(file_path: str):
    import hashlib
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)

    calculated_hash = sha256.hexdigest()
    return calculated_hash