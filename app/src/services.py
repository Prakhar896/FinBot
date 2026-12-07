import os, base64, random, uuid, secrets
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
