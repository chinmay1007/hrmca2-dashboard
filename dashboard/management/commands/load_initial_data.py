import os
import pandas as pd
from django.core.management.base import BaseCommand
from django.conf import settings
from dashboard.models import Employee

class Command(BaseCommand):
    help = 'Loads employee data from cleaned_employee_data.csv'

    def handle(self, *args, **kwargs):
        csv_path = os.path.join(settings.BASE_DIR, 'dashboard', 'data', 'cleaned_employee_data.csv')
        if not os.path.exists(csv_path):
            self.stdout.write(self.style.ERROR(f'CSV not found: {csv_path}'))
            return
        try:
            df = pd.read_csv(csv_path)
            self.stdout.write(self.style.SUCCESS(f'Loaded {len(df)} rows'))

            Employee.objects.all().delete()
            self.stdout.write(self.style.WARNING('Cleared existing data.'))

            for _, row in df.iterrows():
                rating = float(row['Performance_Rating'])
                if rating >= 4.5: reward = "Strategic Excellence Award"
                elif rating >= 4.2: reward = "Outstanding Performer"
                elif rating >= 4.0: reward = "High Achiever"
                elif rating >= 3.8: reward = "Rising Star"
                else: reward = "None"

                Employee.objects.create(
                    employee_id=row['Employee_ID'],
                    timestamp=row.get('Timestamp'),
                    name=row['Employee_Name'],
                    age_group=row['Age_Group'],
                    company_name=row.get('Company_Name', 'MYL Organics'),
                    department=row['Department'],
                    designation=row['Designation'],
                    experience_years=int(row['Experience_Years']),
                    performance_rating=rating,
                    gender=row['Gender'],
                    reward_type=reward,
                )
            self.stdout.write(self.style.SUCCESS('Data loaded successfully.'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {e}'))
