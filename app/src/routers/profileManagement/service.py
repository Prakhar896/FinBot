import logging
from uuid import UUID
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from src import entities
from src.emailCentre import EmailCentre, VerifyEmail
from src.services import Encryption, Universal
from src.routers.helpers import exceptions
from src.routers.helpers.utils import AuthContext
from src.routers.profileManagement import models
from src.services import LiteStore
from src.helpers.dates import DateUtil

class Srcs(exceptions.SrcDefinition):
    GET_USER = "GET_USER"
    GET_USER_ENTITY = "GET_USER_ENTITY"
    CREATE_USER = "CREATE_USER"
    INVOKE_EMAIL_VER = "INVOKE_EMAIL_VERIFICATION"
    UPDATE_USER = "UPDATE_USER"
    # DELETE_USER = "DELETE_USER"
    VERIFY_EMAIL = "VERIFY_EMAIL"
    # CLEAR_SESSIONS = "CLEAR_SESSIONS"
    # RESET_PASSWORD = "RESET_PASSWORD"
    
    @property
    def value(self) -> str:
        return "PROFILEMANAGEMENT {}".format(self._value_)

class ProfileService:
    """Service class for profile management operations.
    """
    
    @staticmethod
    def getUserModel(db: Session, id: UUID | str=None, username: str=None, email: str=None) -> models.UserModel | None:
        """Obtain a valid `UserModel` DTO given identity specifiers. Specify at least one of the candidate keys.

        Args:
            db (Session): The SQLAlchemy database session.
            id (UUID | str, optional): The unique identifier of the user. Defaults to None.
            username (str, optional): The username of the user. Defaults to None.
            email (str, optional): The email address of the user. Defaults to None.

        Returns:
            'models.UserModel | None': The user model if found, otherwise None.
        """
        
        output = ProfileService.getUserEntity(db, id=id, username=username, email=email)
        if isinstance(output, entities.User):
            return models.UserModel.from_orm(output)
        return None
    
    @staticmethod
    def getUserEntity(db: Session, id: UUID | str=None, username: str=None, email: str=None) -> entities.User | None:
        """Obtain a valid `User` entity given identity specifiers. Specify at least one of the candidate keys.

        Args:
            db (Session): The SQLAlchemy database session.
            id (UUID | str, optional): The unique identifier of the user. Defaults to None.
            username (str, optional): The username of the user. Defaults to None.
            email (str, optional): The email address of the user. Defaults to None.

        Raises:
            exceptions.ValidationError: If an invalid user ID is provided.
            exceptions.DatabaseError: If a database error occurs during retrieval.

        Returns:
            'entities.User | None': The user entity if found, otherwise None.
        """
        
        if isinstance(id, str):
            try:
                id = UUID(id)
            except:
                raise exceptions.ValidationError(
                    internal="Invalid UUID string provided for parameter 'id'.",
                    public="The provided user ID is invalid.",
                ).src(Srcs.GET_USER_ENTITY)
        
        try:
            return db.query(entities.User).filter(
                or_(
                    entities.User.id == id if id else False,
                    func.lower(entities.User.username) == username.lower() if username else False,
                    func.lower(entities.User.email) == email.lower() if email else False,
                )
            ).first()
        except Exception as e:
            logging.error(Srcs.GET_USER_ENTITY.msg("Failed to retrieve user; error: {}".format(e)))
            raise exceptions.DatabaseError(str(e)).src(Srcs.GET_USER_ENTITY) from e
    
    @staticmethod
    def createUser(userData: models.UserCreate, db: Session) -> entities.User:
        """Create a new user in the database and obtain its entity.

        Args:
            userData (models.UserCreate): The data required to create a new user.
            db (Session): The SQLAlchemy database session.

        Raises:
            exceptions.ConflictError: If a user with the provided username or email already exists.
            exceptions.DatabaseError: If a database error occurs during user creation.

        Returns:
            'entities.User': The created user entity.
        """
        
        try:
            hashedPwd = Encryption.encodeBcryptHash(userData.password)
            newUser = entities.User(
                username=userData.username,
                email=userData.email,
                pwd_hash=hashedPwd,
                fname=userData.fname,
                lname=userData.lname
            )
            db.add(newUser)
            db.commit()
            db.refresh(newUser)
            
            logging.info(Srcs.CREATE_USER.msg("Created new user with ID '{}' and username '{}'.".format(newUser.id, newUser.username)))
            
            return newUser
        except IntegrityError as ie:
            raise exceptions.ConflictError(
                internal="Integrity error while creating user; error: {}".format(ie),
                public="A user with the provided username or email already exists."
            ).src(Srcs.CREATE_USER) from ie
        except Exception as e:
            logging.error(Srcs.CREATE_USER.msg("Failed to create user; error: {}".format(e)))
            
            raise exceptions.DatabaseError(
                internal="Failed to create user; error: {}".format(e)
            ).src(Srcs.CREATE_USER) from e
    
    @staticmethod
    def invokeEmailVerificationFlow(user: entities.User, db: Session, ignoreCurrentStatus: bool=False) -> bool:
        """Invoke the email verification flow for a user. In other words, generate a verification code, store it, and dispatch a verification email.

        Args:
            user (entities.User): The user entity for whom to invoke the email verification flow.
            db (Session): The SQLAlchemy database session.
            ignoreCurrentStatus (bool, optional): Whether to ignore the current email verification status. Defaults to False.

        Raises:
            exceptions.DatabaseError: If a database error occurs during the verification process.

        Returns:
            bool: True if the verification email was dispatched, False otherwise.
        """
        
        if user.emailVerified and not ignoreCurrentStatus:
            return False
        
        try:
            code = Universal.generateUniqueID(6)
            user.verificationCode = code
            db.commit()
            db.refresh(user)
        except Exception as e:
            logging.error(Srcs.INVOKE_EMAIL_VER.msg("Failed to set verification code for user ID '{}'; error: {}".format(user.id, e)))
            raise exceptions.DatabaseError(
                internal="Failed to set verification code for user ID '{}'; error: {}".format(user.id, e)
            ).src(Srcs.INVOKE_EMAIL_VER) from e
        
        EmailCentre.dispatch(VerifyEmail(user))
        logging.info(Srcs.INVOKE_EMAIL_VER.msg("Dispatched email verification to user ID '{}'.".format(user.id)))
        
        return True
    
    @staticmethod
    def updateUser(userData: models.UserUpdate, targetUser: entities.User, db: Session) -> models.UserModel:
        """Update an existing user's information.

        Args:
            userData (models.UserUpdate): The data for updating the user.
            targetUser (entities.User): The user entity to be updated.
            db (Session): The SQLAlchemy database session.

        Raises:
            exceptions.ServiceError: If the user to be updated does not exist.
            exceptions.DatabaseError: If a database error occurs during the update.

        Returns:
            'models.UserModel': The updated user model DTO.
        """
        if targetUser is None:
            raise exceptions.ServiceError(
                internal="User not provided."
            ).src(Srcs.UPDATE_USER)
        
        changes = []
        
        try:
            # Update fields, if provided
            if userData.username is not None and userData.username != targetUser.username:
                targetUser.username = userData.username
                changes.append("username")
            
            if userData.email is not None and userData.email != targetUser.email:
                # Check if email was just recently changed in activity logs
                if targetUser.activityLogs:
                    count = 20
                    for log in sorted(targetUser.activityLogs, key=lambda x: x.created, reverse=True):
                        if log.title == "Profile Updated" and log.extraInfo and "email" in log.extraInfo.get("updatedFields", []) and DateUtil.minutesBetween(DateUtil.now(), log.created) < 30:
                            raise exceptions.ClientError(
                                internal="User '{}' attempted to change email again too soon.".format(targetUser.id),
                                public="You cannot change your email address again so soon after a recent change."
                            ).src(Srcs.UPDATE_USER)
                        
                        if count <= 0:
                            break
                        else:
                            count -= 1
                
                # Change email verification status if email is updated
                targetUser.email = userData.email
                targetUser.emailVerified = False
                changes.append("email")
            
            if userData.fname is not None and userData.fname != targetUser.fname:
                targetUser.fname = userData.fname
                changes.append("fname")
            
            if userData.lname is not None and userData.lname != targetUser.lname:
                targetUser.lname = userData.lname
                changes.append("lname")
            
            db.commit()
            db.refresh(targetUser)
        except Exception as e:
            raise exceptions.DatabaseError(
                internal="Failed to update user; error: {}".format(e)
            ).src(Srcs.UPDATE_USER) from e
        
        logging.info(Srcs.UPDATE_USER.msg("Updated user with ID '{}'.".format(targetUser.id)))
        
        if changes:
            try:
                log = entities.ActivityLog(
                    title="Profile Updated",
                    description="Updated fields: {}".format(", ".join(changes)),
                    extraInfo={"updatedFields": changes},
                    userID=targetUser.id
                )
                db.add(log)
                db.commit()
            except Exception as e:
                logging.warning(Srcs.UPDATE_USER.msg("Failed to log profile update for user ID '{}'; error: {}".format(targetUser.id, e)))
            
            if "email" in changes:
                ProfileService.invokeEmailVerificationFlow(targetUser, db)
        
        return models.UserModel.from_orm(targetUser)
    
    # @staticmethod
    # def deleteUser(db: Session, targetUser: entities.User, requestingUser: entities.User | None=None) -> None:
    #     """Delete a user from the database.

    #     Args:
    #         db (Session): The SQLAlchemy database session.
    #         targetUser (entities.User): The user entity to be deleted.
    #         requestingUser (entities.User | None): For privileged account deletions, provide the requesting user entity.

    #     Raises:
    #         exceptions.DatabaseError: If a database error occurs during the deletion.
    #         exceptions.ForbiddenError: If the requesting user lacks permissions to delete the target user.
    #     """
    #     if requestingUser and requestingUser.id != targetUser.id:
    #         if not ProfileService.rightsToAccessUser(requestingUser, targetUser):
    #             raise exceptions.ForbiddenError(
    #                 internal="User '{}' attempted to delete user ID '{}' without permissions.".format(requestingUser.id, targetUser.id),
    #                 public="You do not have permission to delete this user."
    #             ).src(Srcs.DELETE_USER)
        
    #     if targetUser.owned_org:
    #         raise exceptions.ClientError(
    #             public="User cannot be deleted until owned organisation is transferred or deleted."
    #         ).src(Srcs.DELETE_USER)
        
    #     try:
    #         db.delete(targetUser)
    #         db.commit()
    #     except Exception as e:
    #         logging.error(Srcs.DELETE_USER.msg("Failed to delete user with ID '{}'; error: {}".format(targetUser.id, e)))
    #         raise exceptions.DatabaseError(
    #             internal="Failed to delete user with ID '{}'; error: {}".format(targetUser.id, e),
    #             public="An error occurred while attempting to delete the user."
    #         ).src(Srcs.DELETE_USER) from e
        
    #     logging.info(Srcs.DELETE_USER.msg("Deleted user with ID '{}'{}.".format(
    #         targetUser.id,
    #         " by requester ID '{}'".format(requestingUser.id) if requestingUser else ""
    #     )))
        
    #     return
    
    @staticmethod
    def verifyEmail(request: models.VerifyEmailRequest, db: Session) -> bool:
        """Verify a user's email using the provided verification code.

        Args:
            request (models.VerifyEmailRequest): The email verification request containing email and code.
            db (Session): The SQLAlchemy database session.

        Raises:
            exceptions.NotFoundError: If the user with the specified email does not exist.
            exceptions.DatabaseError: If a database error occurs during the verification process.

        Returns:
            bool: True if verification is successful, False otherwise.
        """
        
        user = ProfileService.getUserEntity(db, email=request.email)
        
        if user is None:
            return False
        
        if user.emailVerified:
            return True
        if user.verificationCode != request.verificationCode:
            return False
        
        try:
            user.emailVerified = True
            user.verificationCode = None
            db.commit()
            db.refresh(user)
        except Exception as e:
            logging.error(Srcs.VERIFY_EMAIL.msg("Failed to verify email for user ID '{}'; error: {}".format(user.id, e)))
            raise exceptions.DatabaseError(
                internal="Failed to verify email for user ID '{}'; error: {}".format(user.id, e)
            ).src(Srcs.VERIFY_EMAIL) from e
        
        return True
    
    # @staticmethod
    # def clearSessions(authCtx: AuthContext, db: Session, targetUserID: str | None=None):
    #     targetUser = authCtx.user
    #     if targetUserID and targetUserID != str(authCtx.user.id):
    #         try:
    #             targetUserID = UUID(targetUserID)
    #         except:
    #             raise exceptions.ClientError(
    #                 public="Invalid userID provided."
    #             ).src(Srcs.CLEAR_SESSIONS)
            
    #         authCtx.mustBeOwner()
            
    #         targetUser = db.get(entities.User, targetUserID)
    #         if not targetUser:
    #             raise exceptions.NotFoundError(
    #                 public="No such user could be found."
    #             ).src(Srcs.CLEAR_SESSIONS)
            
    #         if not ProfileService.rightsToAccessUser(authCtx.user, targetUser):
    #             raise exceptions.ForbiddenError(
    #                 public="You do not have permission to manage this user."
    #             ).src(Srcs.CLEAR_SESSIONS)
        
    #     targetUser.tokenVer += 1
    #     db.add(targetUser)
    #     db.commit()
        
    #     try:
    #         log = entities.ActivityLog(
    #             title="Login Sessions Invalidated",
    #             description="Your existing authenticated sessions were logged out{}.".format(
    #                 " by an admin" if targetUser.id != authCtx.user.id else ""
    #             ),
    #             userID=targetUser.id
    #         )
    #         db.add(log)
    #         db.commit()
    #     except Exception as e:
    #         logging.warning(Srcs.CLEAR_SESSIONS.msg("Failed to log session logout for user '{}' requested by '{}'; error: {}".format(
    #             targetUser.id,
    #             authCtx.user.id,
    #             e
    #         )))

    #     if targetUser.id != authCtx.user.id:
    #         authCtx.newAuditLog(
    #             db=db,
    #             action="clear_sessions",
    #             resourceLabel=targetUser.username,
    #             resourceID=targetUser.id,
    #             resourceType="member"
    #         )
    
    # @staticmethod
    # def resetPassword(authCtx: AuthContext, db: Session, targetUserID: str):
    #     try:
    #         targetUserID = UUID(targetUserID)
    #     except:
    #         raise exceptions.ClientError(
    #             public="Invalid userID provided."
    #         ).src(Srcs.RESET_PASSWORD)
        
    #     targetUser = db.get(entities.User, targetUserID)
    #     if not targetUser:
    #         raise exceptions.NotFoundError(
    #             public="No such user found."
    #         ).src(Srcs.RESET_PASSWORD)
        
    #     if targetUser.id == authCtx.user.id:
    #         raise exceptions.ClientError(
    #             public="To change your own password, please use the profile functionality."
    #         ).src(Srcs.RESET_PASSWORD)
        
    #     if not ProfileService.rightsToAccessUser(authCtx.user, targetUser):
    #         raise exceptions.ForbiddenError(
    #             public="You do not have permission to manage this user."
    #         ).src(Srcs.RESET_PASSWORD)
        
    #     pwd = Universal.generateUniqueID(customLength=8)
    #     targetUser.pwd_hash = Encryption.encodeBcryptHash(pwd)
    #     targetUser.tokenVer += 1
        
    #     db.add(targetUser)
    #     db.commit()
        
    #     EmailCentre.dispatch(AdminPasswordResetEmail(targetUser, pwd))
        
    #     logging.info(Srcs.RESET_PASSWORD.msg("Owner '{}' ({}) reset '{}' ({}) account password.".format(
    #         authCtx.user.id,
    #         authCtx.user.username,
    #         targetUser.id,
    #         targetUser.username
    #     )))
        
    #     try:
    #         log = entities.ActivityLog(
    #             title="Password Reset",
    #             description="An admin reset this account's password.",
    #             userID=targetUser.id
    #         )
    #         db.add(log)
    #         db.commit()
    #     except Exception as e:
    #         logging.warning(Srcs.RESET_PASSWORD.msg("Failed to log admin password reset for user '{}' by '{}'; error: {}".format(
    #             targetUser.id,
    #             authCtx.user.id,
    #             e
    #         )))

    #     authCtx.newAuditLog(
    #         db=db,
    #         action="reset_password",
    #         resourceLabel=targetUser.username,
    #         resourceID=targetUser.id,
    #         resourceType="member"
    #     )

    #     return True