import smtplib
import ssl
from email.message import EmailMessage
from django.conf import settings

def send_email(email_receiver):
    try:
        print("HI")
        print("setting variables")
        print(settings.EMAIL_HOST_USER)
        email_sender = settings.EMAIL_HOST_USER
        print(email_sender)
        email_password = settings.EMAIL_HOST_PASSWORD
        subject = 'Challenge Registeration'
        body = 'Hi, Thanks for registering for the challenge event with us.\n Any successful copy to be reported by tomorrow 2 pm at Linksmart Technologies Booth(27/07/2023).'
        em = EmailMessage()
        em['From'] = email_sender
        em['To'] = email_receiver
        em['Subject'] = subject
        em.set_content(body)
        # context = ssl.create_default_context()
        print("SETTING UP EMAIL")
        smtp = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT)
        smtp.starttls()
        print("EMAIL SET UP DONE")
        print("LOGGING IN")
        smtp.login(email_sender, email_password)
        print("LOGGED IN")
        print("SENDING")
        smtp.sendmail(email_sender, email_receiver, em.as_string())
        smtp.quit()
        print("SENT")
    except Exception as e:
        print("ERROR SENDING" ,e)
