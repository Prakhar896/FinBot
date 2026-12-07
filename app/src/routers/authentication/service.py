import os, logging, datetime
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from src import entities
from src.helpers.dates import DateUtil
from src.services import Encryption
from src.routers.helpers import exceptions
from src.routers.authentication import models as authModels
from src.routers.profileManagement.service import ProfileService

class Srcs(exceptions.SrcDefinition):
    CREATE_ACCESS_TOKEN = "CREATE_ACCESS_TOKEN"
    OBTAIN_USER_FOR_TOKEN = "OBTAIN_USER_FOR_TOKEN"
    VERIFY_PASSWORD = "VERIFY_PASSWORD"
    AUTHENTICATE_USER = "AUTHENTICATE_USER"
    
    @property
    def value(self) -> str:
        return "AUTHSERVICE {}".format(self._value_)

class AuthenticationService:
    SECRET_KEY = os.environ["AUTH_SECRET_KEY"]
    ALGORITHM = os.environ["AUTH_JWT_ALGORITHM"]
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ["AUTH_ACCESS_TOKEN_EXPIRE_MINUTES"])
    
    @staticmethod
    def tokenExpirationDelta() -> datetime.timedelta:
        """Returns the computed `datetime.timedelta` object for a token's expiration duration.

        Returns:
            datetime.timedelta: Computed `timedelta` instance based on system configuration.
        """
        
        return datetime.timedelta(minutes=AuthenticationService.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    @staticmethod
    def verifyPassword(plainText: str, targetUser: entities.User) -> bool:
        """Verify a plaintext password against a `User`'s hash.

        Args:
            plainText (str): Plain text payload.
            targetUser (entities.User): Target user.

        Returns:
            bool: Verification result.
        """
        
        return Encryption.verifyBcryptHash(plainText, targetUser.pwd_hash)
    
    @staticmethod
    def authenticateUser(db: Session, password: str, username: str=None, email: str=None) -> entities.User:
        """Authenticate a user given their credentials.

        Args:
            db (Session): The SQLAlchemy database session.
            password (str): The plaintext password to verify.
            username (str, optional): The username of the user. Defaults to None.
            email (str, optional): The email address of the user. Defaults to None.

        Raises:
            exceptions.ServiceError: If neither `username` nor `email` is provided.
            exceptions.UnauthorizedError: If the user is not found.
            exceptions.UnauthorizedError: If password verification fails.

        Returns:
            'entities.User': The authenticated user entity.
        """
        
        if username is None and email is None:
            raise exceptions.ServiceError(
                internal="Either 'username' or 'email' must be provided for user authentication."
            ).src(Srcs.AUTHENTICATE_USER)
        
        userEntity = ProfileService.getUserEntity(db, username=username, email=email)
        if userEntity is None:
            raise exceptions.UnauthorizedError(
                internal="User not found for provided credentials.",
                public="Invalid credentials."
            ).src(Srcs.AUTHENTICATE_USER)
        
        if not AuthenticationService.verifyPassword(password, userEntity):
            raise exceptions.UnauthorizedError(
                internal="Password verification failed for user '{}'.".format(userEntity.username),
                public="Invalid credentials."
            ).src(Srcs.AUTHENTICATE_USER)
        
        return userEntity
    
    @staticmethod
    def createAccessToken(claims: authModels.JWTPayload, expirationDelta: datetime.timedelta | None=None) -> str:
        """Returns an encoded JWT given `claims` and an expiration delta (`expirationDelta`).
        Signed with system configured algorithm and secret key.

        Args:
            claims (dict): Given payload to be enncoded in JWT.
            expirationDelta (datetime.timedelta | None, optional): Token duration, i.e expiration `timedelta` instance. Defaults to None.

        Raises:
            exceptions.ServiceError: If an error occurs during token creation.

        Returns:
            str: Encoded JWT as a string.
        """
        
        if not expirationDelta:
            expirationDelta = AuthenticationService.tokenExpirationDelta()
        elif not isinstance(expirationDelta, datetime.timedelta):
            raise exceptions.ServiceError(
                internal="Expected type 'datetime.timedelta' for parameter 'expirationDelta', got {}".format(type(expirationDelta))
            ).src(Srcs.CREATE_ACCESS_TOKEN)
        
        claims.exp = int((DateUtil.now() + expirationDelta).timestamp())
        payload = claims.model_dump()
        
        try:
            encodedToken = jwt.encode(
                claims=payload,
                key=AuthenticationService.SECRET_KEY,
                algorithm=AuthenticationService.ALGORITHM
            )
        except Exception as e:
            logging.error(Srcs.CREATE_ACCESS_TOKEN.msg("Failed to create access token; error: {}".format(e)))
            raise exceptions.ServiceError(
                internal="Failed to create access token; error: {}".format(e),
            ).src(Srcs.CREATE_ACCESS_TOKEN) from e
        
        logging.info(Srcs.CREATE_ACCESS_TOKEN.msg("Created access token for subject '{}'.".format(claims.sub)))
        
        return encodedToken
    
    @staticmethod
    def obtainUserForToken(db: Session, token: str) -> entities.User:
        """Retrieve a `UserModel` instance given JWT credentials.
        Signature and expiration validation will be performed, raising an unauthorised error if need be.

        Args:
            db (Session): SQLAlchemy db `Session`.
            token (str): Encoded JWT string.

        Raises:
            exceptions.UnauthorizedError: The JWT is invalid and thus authorisation has failed.
            exceptions.DatabaseError: If a database error occurs during user retrieval.
            exceptions.ServiceError: If an error occurs in JWT decoding.

        Returns:
            'entities.User': The user associated with the provided JWT.
        """
        try:
            payload = jwt.decode(
                token=token,
                key=AuthenticationService.SECRET_KEY,
                algorithms=[AuthenticationService.ALGORITHM]
            )
            payload = authModels.JWTPayload(**payload)
            userID: str = payload.sub
        except JWTError as je:
            # Invalid JWT / Expired token
            logging.warning(Srcs.OBTAIN_USER_FOR_TOKEN.msg("JWT decoding error: {}".format(je)))
            raise exceptions.UnauthorizedError(
                internal="JWT decoding error: {}".format(je),
                public="Invalid credentials."
            ).src(Srcs.OBTAIN_USER_FOR_TOKEN) from je
        except Exception as e:
            # Unexpected error during decoding
            logging.error(Srcs.OBTAIN_USER_FOR_TOKEN.msg("Unexpected error during JWT decoding: {}".format(e)))
            raise exceptions.ServiceError(
                internal="Unexpected error during JWT decoding: {}".format(e),
                public="Invalid credentials."
            ).src(Srcs.OBTAIN_USER_FOR_TOKEN) from e
        
        user = ProfileService.getUserEntity(db, id=userID)
        if user is None:
            # User not found
            raise exceptions.UnauthorizedError(
                internal="User with ID '{}' not found.".format(userID),
                public="Invalid credentials."
            ).src(Srcs.OBTAIN_USER_FOR_TOKEN) from e
        
        if user.tokenVer != payload.version:
            # Token version mismatch
            raise exceptions.UnauthorizedError(
                internal="Token version mismatch for user ID '{}'.".format(userID),
                public="Invalid credentials."
            ).src(Srcs.OBTAIN_USER_FOR_TOKEN)
        
        return user
