from django.db import models

REWARD_CHOICES = [
    ('None', 'None'),
    ('Strategic Excellence Award', 'Strategic Excellence Award'),
    ('Outstanding Performer', 'Outstanding Performer'),
    ('High Achiever', 'High Achiever'),
    ('Rising Star', 'Rising Star'),
    ('Spot Bonus', 'Spot Bonus'),
    ('Team Leadership Award', 'Team Leadership Award'),
    ('Innovation Champion', 'Innovation Champion'),
    ('Mentorship Recognition', 'Mentorship Recognition'),
]

ACTION_CHOICES = [
    ('No Action', 'No Action'),
    ('Promote', 'Promote'),
    ('Bonus Approved', 'Bonus Approved'),
    ('Training Recommended', 'Training Recommended'),
    ('Performance Review', 'Performance Review'),
    ('Probation Warning', 'Probation Warning'),
]

class Employee(models.Model):
    employee_id = models.CharField(max_length=50, unique=True)
    timestamp = models.DateTimeField(null=True, blank=True)
    name = models.CharField(max_length=150)
    age_group = models.CharField(max_length=20)
    company_name = models.CharField(max_length=100, default='MYL Organics')
    department = models.CharField(max_length=100)
    designation = models.CharField(max_length=100)
    experience_years = models.IntegerField(default=0)
    performance_rating = models.FloatField(default=0.0)
    gender = models.CharField(max_length=20)
    reward_type = models.CharField(max_length=100, choices=REWARD_CHOICES, default='None')
    action_status = models.CharField(max_length=100, choices=ACTION_CHOICES, default='No Action')
    notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.name} ({self.employee_id})"

    class Meta:
        ordering = ['-performance_rating']
