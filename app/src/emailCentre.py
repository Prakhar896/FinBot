import os, logging, resend
from src.emails import *

class Emailer:
    servicesEnabled = False
    
    @staticmethod
    def checkPermissions():
        return os.getenv("EMAILER_ENABLED", "False") == "True"
    
    @staticmethod
    def setup():
        if not Emailer.checkPermissions():
            return
        if not os.getenv("RESEND_API_KEY"):
            logging.warning("EMAILER SETUP: Resend API key not found; email services disabled.")
            return
        
        resend.api_key = os.getenv("RESEND_API_KEY")
        Emailer.servicesEnabled = True
        logging.info("EMAILER SETUP: Services enabled.")
    
    @staticmethod
    def sendEmail(params: resend.Emails.SendParams):
        if not Emailer.servicesEnabled:
            logging.error("EMAILER SENDEMAIL: Attempted to send email while services disabled.")
            return False
        
        try:
            response = resend.Emails.send(params)
            logging.info("EMAILER SENDEMAIL: Email sent to {} with ID: {}".format(params["to"], response['id']))
            return True
        except Exception as e:
            logging.error("EMAILER SENDEMAIL: Failed to send email with error: {}".format(e))
            return False

class EmailCentre:
    @staticmethod
    def setup():
        Emailer.setup()
    
    @staticmethod
    def dispatch(template: EmailTemplate):
        output = Emailer.sendEmail(template.generateDispatchConfig().to_resend_params())
        logging.info("EMAILCENTRE DISPATCH: Email dispatch output: {}".format(output))
        return output
