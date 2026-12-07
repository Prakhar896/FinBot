import logging, resend, os
from abc import ABC, abstractmethod
from src.services import Universal

class DispatchConfig:
    EMAIL_SENDER = os.getenv("EMAIL_SENDER", "FinBot <finbot@system.prakhar.app>")
    
    def __init__(self, destName: str, destEmail: str, subject: str, text: str, html: str):
        self.corrupt = False
        if not Universal.isValidEmail(destEmail):
            logging.error("BASETEMPLATE DISPATCHCONFIG INIT: Invalid email: {}".format(destEmail))
            self.corrupt = True
        
        self.destName = destName
        self.destEmail = destEmail
        self.subject = subject
        self.text = text
        self.html = html
    
    def to_resend_params(self) -> resend.Emails.SendParams:
        return {
            "from": DispatchConfig.EMAIL_SENDER,
            "to": ["{} <{}>".format(self.destName, self.destEmail)],
            "subject": self.subject,
            "text": self.text,
            "html": self.html
        }

class EmailTemplate(ABC):
    @abstractmethod
    def generateDispatchConfig(self) -> 'DispatchConfig':
        """Generate the dispatch config needed to dispatch the email.

        Returns: 
            `DispatchConfig`: The destination email, subject, text content, and HTML content.
        """
        pass