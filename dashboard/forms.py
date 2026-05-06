from django import forms

class PredictionForm(forms.Form):
    experience_years = forms.IntegerField(
        label='Experience (Years)', min_value=0, max_value=40, initial=3,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-secondary'})
    )
    performance_rating = forms.FloatField(
        label='Performance Rating (0-5)', min_value=0.0, max_value=5.0, initial=4.0,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'step': '0.1'})
    )
    threshold_experience = forms.IntegerField(
        label='Min Experience (Years)', min_value=0, max_value=40, initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-info'})
    )
    threshold_rating = forms.FloatField(
        label='Min Performance Rating', min_value=0.0, max_value=5.0, initial=3.5,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-info', 'step': '0.1'})
    )


class AddEmployeeForm(forms.Form):
    employee_id = forms.CharField(
        label='Employee ID', max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'placeholder': 'e.g. EMP008'})
    )
    name = forms.CharField(
        label='Full Name', max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'placeholder': 'Employee Name'})
    )
    age_group = forms.ChoiceField(
        label='Age Group',
        choices=[('18-20','18-20'),('20-25','20-25'),('25-30','25-30'),('30-35','30-35'),('35+','35+')],
        widget=forms.Select(attrs={'class': 'form-control bg-dark text-white border-secondary'})
    )
    department = forms.CharField(
        label='Department', max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'placeholder': 'e.g. Customer Support'})
    )
    designation = forms.CharField(
        label='Designation', max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'placeholder': 'e.g. Customer Care Executive'})
    )
    experience_years = forms.IntegerField(
        label='Experience (Years)', min_value=0, max_value=40, initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-secondary'})
    )
    performance_rating = forms.FloatField(
        label='Performance Rating (0-5)', min_value=0.0, max_value=5.0, initial=3.5,
        widget=forms.NumberInput(attrs={'class': 'form-control bg-dark text-white border-secondary', 'step': '0.1'})
    )
    gender = forms.ChoiceField(
        label='Gender',
        choices=[('Male','Male'),('Female','Female'),('Other','Other')],
        widget=forms.Select(attrs={'class': 'form-control bg-dark text-white border-secondary'})
    )
