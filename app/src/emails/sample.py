from src.emails import EmailTemplate, DispatchConfig
from src.emails.jinjaEnv import env as TemplatesEnv

class SampleEmail(EmailTemplate):
    text = """Title: {}
    
    Heading: {}
    """
    
    def __init__(self, destName: str, destEmail: str):
        self.destName = destName
        self.destEmail = destEmail
        self.title = "Sample Email Title"
        self.heading = "This is a sample email heading."
    
    # Required method
    def generateDispatchConfig(self) -> DispatchConfig:
        return DispatchConfig(
            destName=self.destName,
            destEmail=self.destEmail,
            subject="Sample Email Subject",
            text=SampleEmail.generateText(self.title, self.heading),
            html=TemplatesEnv.get_template('sample.html').render(title=self.title, heading=self.heading)
        )
    
    @staticmethod
    def generateText(title: str, heading: str) -> str:
        return SampleEmail.text.format(title, heading)