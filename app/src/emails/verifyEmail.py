from src.emails import EmailTemplate, DispatchConfig
from src.emails.jinjaEnv import env as TemplatesEnv
from src.services import Universal
from src.entities import User

class VerifyEmail(EmailTemplate):
    text = """Dear {},
    
    To finish signing up, please enter the verification code below.
    
    Verification Code: {}
    
    If you did not request this code, please ignore this email.
    This is a system-generated email by FinBot. Please do not reply.
    
    {}
    """
    
    def __init__(self, user: User):
        self.destName = user.displayName or user.username
        self.destEmail = user.email
        self.verificationCode = user.verificationCode
    
    # Required method
    def generateDispatchConfig(self) -> DispatchConfig:
        return DispatchConfig(
            destName=self.destName,
            destEmail=self.destEmail,
            subject="Verify Email | FinBot",
            text=self.generateText(),
            html=TemplatesEnv.get_template('verifyEmail.html').render(
                username=self.destName,
                verificationCode=self.verificationCode,
                copyright=Universal.COPYRIGHT
            )
        )
    
    def generateText(self) -> str:
        return VerifyEmail.text.format(
            self.destName,
            self.verificationCode,
            Universal.COPYRIGHT
        )