from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError
from models import User

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', 
                                    validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Sign Up')
    
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already exists. Please choose a different one.')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please use a different one.')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class ActivitySelectionForm(FlaskForm):
    activity_type = SelectField('Select Activity', 
                               choices=[
                                   ('Pattern Recognition', 'Pattern Recognition'),
                                   ('Picture-Word', 'Picture-Word Matching'),
                                   ('Sequence Recall', 'Sequence Recall'),
                                   ('Daily Routine', 'Daily Routine')
                               ])
    num_questions = SelectField('Number of Questions', 
                               choices=[('10', '10 Questions'), 
                                       ('20', '20 Questions'),
                                       ('30', '30 Questions'),
                                       ('40', '40 Questions')],
                               default='20')
    submit = SubmitField('Start Activity')