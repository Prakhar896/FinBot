import os, base64, random, uuid, secrets, threading, shutil, json
from passlib.context import CryptContext
from pydantic import EmailStr, BaseModel

class EmailModel(BaseModel):
    email: EmailStr

class Encryption:
    crypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    @staticmethod
    def generateSecret(length=10):
        return secrets.token_urlsafe(length)

    @staticmethod
    def encodeToB64(inputString):
        """Encode a string to Base64."""
        return base64.b64encode(inputString.encode('utf-8')).decode('ascii')

    @staticmethod
    def decodeFromB64(b64String):
        """Decode a Base64 string."""
        return base64.b64decode(b64String.encode('ascii')).decode('utf-8')

    @staticmethod
    def isBase64(payload):
        """Check if a string is valid Base64."""
        try:
            hashBytes = payload.encode("ascii")
            return base64.b64encode(base64.b64decode(hashBytes)) == hashBytes
        except Exception:
            return False

    @staticmethod
    def encodeBcryptHash(inputString):
        return Encryption.crypt_context.hash(inputString)

    @staticmethod
    def verifyBcryptHash(inputString, hashString):
        return Encryption.crypt_context.verify(inputString, hashString)

class Universal:
    '''This class contains universal methods and variables that can be used across the entire project. Project-wide standards and conventions (such as datetime format) are also defined here.'''

    COPYRIGHT = "© 2026 Prakhar Trivedi. All rights reserved."
    SYSTEM_EMAIL = "finbot@prakhar.app"
    version = None
    store = {}

    @staticmethod
    def getVersion():
        if Universal.version != None:
            return Universal.version
        if not os.path.isfile(os.path.join(os.getcwd(), 'version.txt')):
            return None
        else:
            with open('version.txt', 'r') as f:
                fileData = f.read()
                Universal.version = fileData
                return fileData

    @staticmethod
    def generateUniqueID(customLength=None, notIn=[], raw=False) -> 'uuid.UUID | str':
        if customLength == None:
            if raw:
                return uuid.uuid4()
            else:
                return str(uuid.uuid4())
        else:
            source = list("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
            out = ''.join(random.choices(source, k=customLength))
            while out in notIn:
                out = ''.join(random.choices(source, k=customLength))
            return out

    @staticmethod
    def isValidEmail(email: str) -> bool:
        try:
            EmailModel(email=email)
            return True
        except:
            return False

class FileOps:
    ALLOWED_EXTENSIONS = os.getenv("ALLOWED_FILE_EXTENSIONS", "png,jpg,jpeg").lower().split(",")
    
    @staticmethod
    def exists(path: str, type: str="folder"):
        '''Check the existence of a file/folder. Provide 'path' and 'type'.
        Valid values for 'type' include 'folder' and 'file'.
        Raises `ValueError` if an invalid type value is provided.'''
        if type not in ["folder", "file"]:
            raise ValueError("Invalid type provided. Must be 'folder' or 'file'.")

        if type == "file":
            return os.path.isfile(path)
        else:
            return os.path.isdir(path)

    @staticmethod
    def createFolder(relativePath: str) -> bool | str:
        if FileOps.exists(os.path.join(os.getcwd(), relativePath), type="folder"):
            return True

        try:
            os.mkdir(os.path.join(os.getcwd(), relativePath))
            return True
        except Exception as e:
            return "ERROR: Failed to create folder '{}'; error: {}".format(relativePath, e)

    @staticmethod
    def getFilenames(relativeFolderPath: str) -> list[str] | str:
        if not FileOps.exists(os.path.join(os.getcwd(), relativeFolderPath), type="folder"):
            return []

        try:
            files = os.listdir(os.path.join(os.getcwd(), relativeFolderPath))
            return files
        except Exception as e:
            return "ERROR: Failed to list files in folder '{}'; error: {}".format(relativeFolderPath, e)

    @staticmethod
    def deleteFolder(relativePath: str) -> bool | str:
        if not FileOps.exists(os.path.join(os.getcwd(), relativePath), type="folder"):
            return True

        try:
            shutil.rmtree(os.path.join(os.getcwd(), relativePath))
            return True
        except Exception as e:
            return "ERROR: Failed to delete folder '{}'; error: {}".format(relativePath, e)

    @staticmethod
    def deleteFile(relativePath: str) -> bool | str:
        if not FileOps.exists(os.path.join(os.getcwd(), relativePath), type="file"):
            return True

        try:
            os.remove(os.path.join(os.getcwd(), relativePath))
            return True
        except Exception as e:
            return "ERROR: Failed to remove file '{}'; error: {}".format(relativePath, e)

    @staticmethod
    def getFileExtension(path: str):
        return os.path.splitext(path)[1].replace(".", "")
    
    @staticmethod
    def allowedFileExtension(filename: str) -> bool:
        """
        Check if the file has an allowed extension.
        """
        return FileOps.getFileExtension(filename).lower() in FileOps.ALLOWED_EXTENSIONS


class LiteStore:
    """Lightweight key-value thread safe store for storing lightweight persistent data.

    Sample usage:
    ```python
    from services import LiteStore

    LiteStore.setup() # Setup LiteStore safely and loads data into memory. Will create `LiteStore.dataFile` if it does not exist. Used for persistent storage.

    LiteStore.set("someKey", "value") # Set a key-value pair in the store. The update will persist instantly, provided no other `set` operation is in progress.
    value = LiteStore.read("someKey") # Read a value from the store. Returns `None` if the key does not exist. Awaits any ongoing `set` operations.

    LiteStore.delete("someKey") # Deletes a key-value pair from the store.
    ```
    """

    dataFile = 'liteStore.json'
    data: dict | None = None
    dataFileLock = threading.Lock()
    inMemoryStateLock = threading.Lock()

    @staticmethod
    def setup():
        """Setup LiteStore and load data into memory.

        Returns: `bool | str`: True if setup is successful, error string otherwise.
        """

        try:
            if not os.path.isfile(os.path.join(os.getcwd(), LiteStore.dataFile)):
                LiteStore.data = {}
                LiteStore.write()
            else:
                LiteStore.load()
            return True
        except Exception as e:
            return "ERROR: Failed to setup LiteStore; error: {}".format(e)

    @staticmethod
    def write():
        """Writes `LiteStore.data` (in-memory state) to `LiteStore.dataFile` (persistent storage).

        Thread-safe operation.

        Returns: `bool | str`: True if write is successful, error string otherwise.
        """

        with LiteStore.dataFileLock:
            try:
                with open(LiteStore.dataFile, 'w') as f:
                    json.dump(LiteStore.data, f, indent=4 if os.environ.get("DEBUG_MODE", "False") == "True" else None)
                return True
            except Exception as e:
                return "ERROR: Failed to write LiteStore data; error: {}".format(e)

    @staticmethod
    def load():
        """Loads `LiteStore.dataFile` (persistent storage) to `LiteStore.data` (in-memory state).

        Thread-safe operation.

        Returns: `bool | str`: True if load is successful, error string otherwise.
        """

        with LiteStore.dataFileLock:
            try:
                with open(LiteStore.dataFile, 'r') as f:
                    LiteStore.data = json.load(f)
                return True
            except Exception as e:
                return "ERROR: Failed to read LiteStore data; error: {}".format(e)

    @staticmethod
    def set(keyName, value):
        """Sets a key-value pair in the store.

        Thread-safe operation. The update will persist instantly, provided no other `set` operation is in progress.

        Returns: `bool | str`: True if set is successful, error string otherwise.
        """

        with LiteStore.inMemoryStateLock:
            try:
                if not LiteStore.data:
                    LiteStore.data = {}

                LiteStore.data[keyName] = value
                return LiteStore.write()
            except Exception as e:
                return "ERROR: Failed to set key '{}'; error: {}".format(keyName, e)

    @staticmethod
    def read(keyName):
        """Reads a value from the store.

        Thread-safe operation. Returns `None` if the key does not exist. Awaits any ongoing `set` operations.

        Returns: `Any | None`: The value associated with the key, or `None` if the key does not exist.
        """

        with LiteStore.inMemoryStateLock:
            return LiteStore.data.get(keyName, None) if LiteStore.data else None

    @staticmethod
    def delete(keyName):
        """Deletes a key-value pair from the store.

        Thread-safe operation.

        Returns: `bool | str`: True if delete is successful, error string otherwise.
        """

        try:
            with LiteStore.inMemoryStateLock:
                if keyName in LiteStore.data:
                    del LiteStore.data[keyName]
                    return LiteStore.write()

            return True  # Key does not exist, nothing to delete
        except Exception as e:
            return "ERROR: Failed to delete key '{}'; error: {}".format(keyName, e)
