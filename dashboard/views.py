import json
import plotly.graph_objects as go
import plotly.utils
import pandas as pd
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import models as db_models
from django.utils import timezone
from django.contrib import messages

from .models import Employee, REWARD_CHOICES, ACTION_CHOICES
from .forms import PredictionForm, AddEmployeeForm
from .prediction_utils import predict_reward_eligibility_util


# ── AI INSIGHT ENGINE ──
def generate_ai_insights(df):
    insights = []
    if df.empty:
        return [{"icon": "fas fa-info-circle", "color": "info", "title": "No Data", "text": "Add employees to generate insights."}]

    total = len(df)

    # 1. Top Department (by avg rating, with full breakdown)
    dept_avg = df.groupby('Department')['Performance_Rating'].agg(['mean', 'count']).sort_values('mean', ascending=False)
    top_dept = dept_avg.index[0]
    top_dept_avg = dept_avg.loc[top_dept, 'mean']
    top_dept_cnt = int(dept_avg.loc[top_dept, 'count'])
    low_dept = dept_avg.index[-1]
    low_dept_avg = dept_avg.loc[low_dept, 'mean']
    insights.append({
        "icon": "fas fa-trophy", "color": "warning", "title": "Top Department",
        "text": f"<strong>{top_dept}</strong> leads with avg rating <strong>{top_dept_avg:.2f}/5</strong> ({top_dept_cnt} employee{'s' if top_dept_cnt > 1 else ''}). Lowest: <strong>{low_dept}</strong> at <strong>{low_dept_avg:.2f}/5</strong>."
    })

    # 2. Star Performer
    top = df.loc[df['Performance_Rating'].idxmax()]
    insights.append({
        "icon": "fas fa-star", "color": "warning", "title": "Star Performer",
        "text": f"<strong>{top['Name']}</strong> ({top['Department']}, {int(top['Experience_Years'])}y exp) has the highest rating of <strong>{top['Performance_Rating']}/5</strong>."
    })

    # 3. Tier Breakdown (accurate)
    tier_e = len(df[df['Performance_Rating'] >= 4.5])
    tier_o = len(df[(df['Performance_Rating'] >= 4.2) & (df['Performance_Rating'] < 4.5)])
    tier_h = len(df[(df['Performance_Rating'] >= 4.0) & (df['Performance_Rating'] < 4.2)])
    tier_r = len(df[(df['Performance_Rating'] >= 3.8) & (df['Performance_Rating'] < 4.0)])
    tier_n = len(df[df['Performance_Rating'] < 3.8])
    rewarded = tier_e + tier_o + tier_h + tier_r
    insights.append({
        "icon": "fas fa-gift", "color": "success", "title": "Reward Coverage",
        "text": f"<strong>{rewarded}/{total}</strong> employees rewarded ({rewarded/total*100:.0f}%): "
                f"Excellence: <strong>{tier_e}</strong>, Outstanding: <strong>{tier_o}</strong>, "
                f"High Achiever: <strong>{tier_h}</strong>, Rising Star: <strong>{tier_r}</strong>, "
                f"None: <strong>{tier_n}</strong>."
    })

    # 4. Gender balance (accurate counts)
    gc = df['Gender'].value_counts()
    parts = [f"<strong>{cnt} {g}</strong> ({cnt/total*100:.0f}%)" for g, cnt in gc.items()]
    balance_note = ""
    if len(gc) == 1:
        balance_note = " Consider hiring for diversity."
    elif gc.max() / total > 0.7:
        balance_note = " Gender ratio is skewed — consider diversity initiatives."
    else:
        balance_note = " Workforce is reasonably balanced."
    insights.append({
        "icon": "fas fa-venus-mars", "color": "primary", "title": "Gender Distribution",
        "text": f"Workforce: {', '.join(parts)}.{balance_note}"
    })

    # 5. Underperformers (below 3.8)
    low = df[df['Performance_Rating'] < 3.8]
    if not low.empty:
        details = [f"{r['Name']} ({r['Performance_Rating']}/5, {r['Department']})" for _, r in low.iterrows()]
        insights.append({
            "icon": "fas fa-exclamation-triangle", "color": "danger", "title": f"Needs Improvement ({len(low)} employee{'s' if len(low) > 1 else ''})",
            "text": f"{', '.join(details)}. Consider coaching or training programs."
        })
    else:
        insights.append({
            "icon": "fas fa-check-circle", "color": "success", "title": "All Above Threshold",
            "text": "Every employee scored <strong>3.8 or above</strong>. No underperformers detected."
        })

    # 6. Experience-Performance link
    if total > 2:
        corr = df['Experience_Years'].corr(df['Performance_Rating'])
        if pd.isna(corr):
            desc = "insufficient data to determine"
        elif corr > 0.6:
            desc = f"strong positive ({corr:.2f}) — experienced staff perform better"
        elif corr > 0.3:
            desc = f"moderate positive ({corr:.2f}) — experience somewhat helps"
        elif corr > -0.3:
            desc = f"weak ({corr:.2f}) — experience has little impact on ratings"
        else:
            desc = f"negative ({corr:.2f}) — newer employees may outperform seniors"
        insights.append({
            "icon": "fas fa-chart-line", "color": "info", "title": "Experience vs Performance",
            "text": f"Correlation is <strong>{desc}</strong>."
        })

    # 7. Experience distribution
    avg_exp = df['Experience_Years'].mean()
    max_exp = df.loc[df['Experience_Years'].idxmax()]
    min_exp = df.loc[df['Experience_Years'].idxmin()]
    insights.append({
        "icon": "fas fa-briefcase", "color": "secondary", "title": "Workforce Experience",
        "text": f"Average: <strong>{avg_exp:.1f} years</strong>. "
                f"Most experienced: <strong>{max_exp['Name']}</strong> ({int(max_exp['Experience_Years'])}y). "
                f"Newest: <strong>{min_exp['Name']}</strong> ({int(min_exp['Experience_Years'])}y). "
                f"{'Senior-heavy team.' if avg_exp > 5 else 'Young and growing team.'}"
    })

    # 8. Department diversity
    dept_count = df['Department'].nunique()
    dept_sizes = df['Department'].value_counts()
    largest = dept_sizes.idxmax()
    insights.append({
        "icon": "fas fa-building", "color": "info", "title": "Department Spread",
        "text": f"<strong>{dept_count} departments</strong> across the organization. "
                f"Largest: <strong>{largest}</strong> ({dept_sizes.max()} employees, {dept_sizes.max()/total*100:.0f}% of workforce)."
    })

    return insights


# ── SHARED CHART BUILDER ──
def build_charts(df):
    """Build all 7 Plotly charts from a DataFrame. Explicitly converts all
    pandas types to plain Python to avoid Plotly's binary bdata serialization."""
    charts = {}
    if df.empty:
        return charts

    layout_common = dict(
        template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)', margin=dict(l=40, r=30, t=50, b=40),
        font=dict(size=11)
    )

    # 1. Avg Rating by Department
    dept_avg = df.groupby('Department')['Performance_Rating'].mean().reset_index()
    dept_avg = dept_avg.sort_values('Performance_Rating', ascending=False)
    da_dept  = dept_avg['Department'].tolist()
    da_rat   = [round(float(v), 2) for v in dept_avg['Performance_Rating'].tolist()]
    fig1 = go.Figure(go.Bar(
        x=da_dept, y=da_rat,
        marker=dict(color=da_rat, colorscale='Viridis', cmin=3.0, cmax=5.0, showscale=False),
        text=da_rat, textposition='outside'
    ))
    fig1.update_layout(**layout_common, title='Avg Rating by Department', title_x=0.5,
                       yaxis=dict(range=[0, 5.5], title='Rating', dtick=1),
                       xaxis=dict(title=''))
    charts['dept_chart'] = json.dumps(fig1, cls=plotly.utils.PlotlyJSONEncoder)

    # 2. Reward Distribution — donut
    rew = df['Reward_Type'].value_counts().reset_index()
    rew.columns = ['Reward_Type', 'Count']
    rew_labels = rew['Reward_Type'].tolist()
    rew_vals   = [int(v) for v in rew['Count'].tolist()]
    colors_map = {
        'Strategic Excellence Award': '#ffd700', 'Outstanding Performer': '#c0c0c0',
        'High Achiever': '#cd7f32', 'Rising Star': '#4ecca3', 'None': '#475569'
    }
    rew_colors = [colors_map.get(r, '#6366f1') for r in rew_labels]
    fig2 = go.Figure(go.Pie(
        labels=rew_labels, values=rew_vals, hole=0.45,
        marker=dict(colors=rew_colors),
        textinfo='label+value+percent', textfont_size=10,
        hovertemplate='<b>%{label}</b><br>Count: %{value}<br>%{percent}<extra></extra>'
    ))
    fig2.update_layout(**layout_common, title='Reward Distribution', title_x=0.5,
                       showlegend=False)
    charts['reward_chart'] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)

    # 3. Gender Distribution — pie (REAL counts)
    gc = df['Gender'].value_counts().reset_index()
    gc.columns = ['Gender', 'Count']
    gc_labels = gc['Gender'].tolist()
    gc_vals   = [int(v) for v in gc['Count'].tolist()]
    gen_colors = {'Female': '#ec4899', 'Male': '#3b82f6', 'Other': '#10b981'}
    gc_colors  = [gen_colors.get(g, '#6366f1') for g in gc_labels]
    fig3 = go.Figure(go.Pie(
        labels=gc_labels, values=gc_vals,
        marker=dict(colors=gc_colors),
        textinfo='label+value+percent', textfont_size=12,
        hovertemplate='<b>%{label}</b><br>Count: %{value}<br>%{percent}<extra></extra>'
    ))
    fig3.update_layout(**layout_common, title='Gender Distribution', title_x=0.5,
                       showlegend=True,
                       legend=dict(orientation='h', yanchor='bottom', y=-0.3, xanchor='center', x=0.5))
    charts['gender_chart'] = json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder)

    # 4. Experience vs Rating — scatter grouped by dept
    fig4 = go.Figure()
    for dept in sorted(df['Department'].unique()):
        sub = df[df['Department'] == dept]
        fig4.add_trace(go.Scatter(
            x=[int(v) for v in sub['Experience_Years'].tolist()],
            y=[float(v) for v in sub['Performance_Rating'].tolist()],
            mode='markers+text', name=dept,
            text=sub['Name'].tolist(), textposition='top center', textfont_size=9,
            marker=dict(size=12, opacity=0.85),
            hovertemplate='<b>%{text}</b><br>Exp: %{x}y<br>Rating: %{y}<extra>' + dept + '</extra>'
        ))
    min_exp = max(0, int(df['Experience_Years'].min()) - 1)
    max_exp = int(df['Experience_Years'].max()) + 1
    min_rat = max(0.0, round(float(df['Performance_Rating'].min()) - 0.3, 1))
    max_rat = min(5.5, round(float(df['Performance_Rating'].max()) + 0.3, 1))
    fig4.update_layout(**layout_common, title='Experience vs Performance', title_x=0.5,
                       xaxis=dict(title='Experience (Years)', range=[min_exp, max_exp], dtick=1),
                       yaxis=dict(title='Rating', range=[min_rat, max_rat], dtick=0.5),
                       legend=dict(font=dict(size=9)))
    charts['exp_chart'] = json.dumps(fig4, cls=plotly.utils.PlotlyJSONEncoder)

    # 5. Age Group Distribution — bar
    age_order = ['18-20', '20-25', '25-30', '30-35', '35+']
    ag = df['Age_Group'].value_counts().reindex(age_order, fill_value=0).reset_index()
    ag.columns = ['Age_Group', 'Count']
    ag_x = ag['Age_Group'].tolist()
    ag_y = [int(v) for v in ag['Count'].tolist()]
    fig5 = go.Figure(go.Bar(
        x=ag_x, y=ag_y,
        marker=dict(color=['#6366f1', '#8b5cf6', '#a78bfa', '#c4b5fd', '#e9d5ff']),
        text=ag_y, textposition='outside',
        hovertemplate='<b>%{x}</b><br>Count: %{y}<extra></extra>'
    ))
    fig5.update_layout(**layout_common, title='Age Group Distribution', title_x=0.5,
                       yaxis=dict(title='Employees', dtick=1),
                       xaxis=dict(title='Age Group'))
    charts['age_chart'] = json.dumps(fig5, cls=plotly.utils.PlotlyJSONEncoder)

    # 6. Individual Performance Ratings — horizontal bar
    sorted_df = df.sort_values('Performance_Rating')
    names_list  = sorted_df['Name'].tolist()
    rating_list = [float(v) for v in sorted_df['Performance_Rating'].tolist()]
    bar_colors  = ['#ef4444' if r < 3.8 else '#f59e0b' if r < 4.0 else '#10b981'
                   for r in rating_list]
    fig6 = go.Figure(go.Bar(
        x=rating_list, y=names_list,
        orientation='h', marker=dict(color=bar_colors),
        text=rating_list, textposition='outside',
        hovertemplate='<b>%{y}</b><br>Rating: %{x}<extra></extra>'
    ))
    fig6.update_layout(**layout_common, title='Individual Performance Ratings', title_x=0.5,
                       xaxis=dict(title='Rating', range=[0, 5.5], dtick=1),
                       yaxis=dict(title='', automargin=True),
                       height=max(280, len(sorted_df) * 32 + 80))
    charts['rating_chart'] = json.dumps(fig6, cls=plotly.utils.PlotlyJSONEncoder)

    # 7. Department Employee Count
    dept_cnt = df['Department'].value_counts().reset_index()
    dept_cnt.columns = ['Department', 'Count']
    dept_cnt = dept_cnt.sort_values('Count', ascending=False)
    dc_x = dept_cnt['Department'].tolist()
    dc_y = [int(v) for v in dept_cnt['Count'].tolist()]
    fig7 = go.Figure(go.Bar(
        x=dc_x, y=dc_y,
        marker=dict(color=dc_y, colorscale='Blues', showscale=False),
        text=dc_y, textposition='outside',
        hovertemplate='<b>%{x}</b><br>Employees: %{y}<extra></extra>'
    ))
    fig7.update_layout(**layout_common, title='Employees per Department', title_x=0.5,
                       yaxis=dict(title='Count', dtick=1),
                       xaxis=dict(title=''))
    charts['dept_count_chart'] = json.dumps(fig7, cls=plotly.utils.PlotlyJSONEncoder)

    return charts


# ── DASHBOARD VIEW ──
def dashboard_view(request):
    employees = Employee.objects.all()
    emp_list = list(employees.values(
        'id', 'employee_id', 'name', 'age_group', 'company_name',
        'department', 'designation', 'experience_years',
        'performance_rating', 'gender', 'reward_type', 'action_status', 'notes'
    ))
    df = pd.DataFrame(emp_list) if emp_list else pd.DataFrame()

    if not df.empty:
        df.rename(columns={
            'name': 'Name', 'department': 'Department', 'designation': 'Designation',
            'experience_years': 'Experience_Years', 'performance_rating': 'Performance_Rating',
            'gender': 'Gender', 'age_group': 'Age_Group', 'reward_type': 'Reward_Type'
        }, inplace=True)

    charts = build_charts(df)

    departments = sorted(Employee.objects.values_list('department', flat=True).distinct())
    genders = sorted(Employee.objects.values_list('gender', flat=True).distinct())
    total = Employee.objects.count()
    eligible = Employee.objects.exclude(reward_type='None').count()
    avg_rating = Employee.objects.aggregate(db_models.Avg('performance_rating'))['performance_rating__avg']
    min_rating = Employee.objects.aggregate(db_models.Min('performance_rating'))['performance_rating__min'] or 0
    max_rating = Employee.objects.aggregate(db_models.Max('performance_rating'))['performance_rating__max'] or 5

    context = {
        'employees_json': json.dumps(emp_list, default=str),
        'charts_json': json.dumps(charts),
        'departments_json': json.dumps(departments),
        'genders_json': json.dumps(genders),
        'reward_options': [c[0] for c in REWARD_CHOICES],
        'action_options': [c[0] for c in ACTION_CHOICES],
        'total_employees': total,
        'eligible_for_reward': eligible,
        'avg_rating': f"{avg_rating:.2f}" if avg_rating else "N/A",
        'min_rating': min_rating,
        'max_rating': max_rating,
    }
    return render(request, 'dashboard/dashboard.html', context)


# ── ADD EMPLOYEE VIEW ──
def add_employee_view(request):
    form = AddEmployeeForm()
    if request.method == 'POST':
        form = AddEmployeeForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            # Determine reward
            rating = d['performance_rating']
            if rating >= 4.5: reward = "Strategic Excellence Award"
            elif rating >= 4.2: reward = "Outstanding Performer"
            elif rating >= 4.0: reward = "High Achiever"
            elif rating >= 3.8: reward = "Rising Star"
            else: reward = "None"

            Employee.objects.create(
                employee_id=d['employee_id'],
                timestamp=timezone.now(),
                name=d['name'],
                age_group=d['age_group'],
                company_name='MYL Organics',
                department=d['department'],
                designation=d['designation'],
                experience_years=d['experience_years'],
                performance_rating=d['performance_rating'],
                gender=d['gender'],
                reward_type=reward,
            )
            messages.success(request, f"Employee {d['name']} added successfully!")
            return redirect('dashboard:dashboard')

    return render(request, 'dashboard/add_employee.html', {'form': form})


# ── API: ADD EMPLOYEE (AJAX) ──
@csrf_exempt
def api_add_employee(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body)
        rating = float(data.get('performance_rating', 0))
        if rating >= 4.5: reward = "Strategic Excellence Award"
        elif rating >= 4.2: reward = "Outstanding Performer"
        elif rating >= 4.0: reward = "High Achiever"
        elif rating >= 3.8: reward = "Rising Star"
        else: reward = "None"

        emp = Employee.objects.create(
            employee_id=data['employee_id'],
            timestamp=timezone.now(),
            name=data['name'],
            age_group=data.get('age_group', '20-25'),
            company_name='MYL Organics',
            department=data['department'],
            designation=data.get('designation', ''),
            experience_years=int(data.get('experience_years', 0)),
            performance_rating=rating,
            gender=data.get('gender', 'Other'),
            reward_type=reward,
        )
        return JsonResponse({
            'status': 'ok', 'id': emp.id, 'name': emp.name,
            'employee_id': emp.employee_id, 'reward_type': reward
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


# ── API: UPDATE EMPLOYEE FIELD ──
@csrf_exempt
def api_update_employee(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body)
        emp = get_object_or_404(Employee, id=data['id'])
        field = data['field']
        value = data['value']
        if field == 'reward_type':
            emp.reward_type = value
        elif field == 'action_status':
            emp.action_status = value
        elif field == 'notes':
            emp.notes = value
        else:
            return JsonResponse({'error': f'Unknown field: {field}'}, status=400)
        emp.save()
        return JsonResponse({'status': 'ok', 'name': emp.name, 'field': field, 'value': value})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


# ── API: AI INSIGHTS ──
@csrf_exempt
def api_ai_insights(request):
    emp_list = list(Employee.objects.values(
        'name', 'department', 'experience_years', 'performance_rating',
        'gender', 'age_group', 'reward_type'
    ))
    df = pd.DataFrame(emp_list)
    df.rename(columns={
        'name': 'Name', 'department': 'Department',
        'experience_years': 'Experience_Years', 'performance_rating': 'Performance_Rating',
        'gender': 'Gender', 'age_group': 'Age_Group', 'reward_type': 'Reward_Type'
    }, inplace=True)
    return JsonResponse({'insights': generate_ai_insights(df)})


# ── API: LIVE CHART DATA (with filters) ──
@csrf_exempt
def api_chart_data(request):
    """Return filtered chart JSON + KPI stats for live dashboard updates."""
    # Read filter params
    dept    = request.GET.get('dept', '')
    gender  = request.GET.get('gender', '')
    reward  = request.GET.get('reward', '')
    rat_min = request.GET.get('rat_min', '')
    rat_max = request.GET.get('rat_max', '')

    qs = Employee.objects.all()
    if dept:
        qs = qs.filter(department=dept)
    if gender:
        qs = qs.filter(gender=gender)
    if reward:
        qs = qs.filter(reward_type=reward)

    emp_list = list(qs.values(
        'id', 'employee_id', 'name', 'age_group', 'company_name',
        'department', 'designation', 'experience_years',
        'performance_rating', 'gender', 'reward_type', 'action_status', 'notes'
    ))
    df = pd.DataFrame(emp_list) if emp_list else pd.DataFrame()

    if not df.empty:
        df.rename(columns={
            'name': 'Name', 'department': 'Department', 'designation': 'Designation',
            'experience_years': 'Experience_Years', 'performance_rating': 'Performance_Rating',
            'gender': 'Gender', 'age_group': 'Age_Group', 'reward_type': 'Reward_Type'
        }, inplace=True)
        # Apply rating range filter
        if rat_min:
            df = df[df['Performance_Rating'] >= float(rat_min)]
        if rat_max:
            df = df[df['Performance_Rating'] <= float(rat_max)]

    charts = build_charts(df)

    # KPI stats for the filtered set
    total = len(df)
    eligible = len(df[df['Reward_Type'] != 'None']) if not df.empty else 0
    avg_rat = round(df['Performance_Rating'].mean(), 2) if not df.empty else None

    return JsonResponse({
        'charts': charts,
        'kpi': {
            'total': total,
            'eligible': eligible,
            'avg_rating': f"{avg_rat:.2f}" if avg_rat is not None else "N/A",
        },
        'employees': emp_list,
    })


# ── PREDICTION VIEW ──
def prediction_view(request):
    prediction_result = None
    reward_type = None
    details = None
    form = PredictionForm()

    if request.method == 'POST':
        form = PredictionForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            thresholds = {
                'experience': d['threshold_experience'],
                'rating': d['threshold_rating'],
            }
            res, msg = predict_reward_eligibility_util(
                d['experience_years'], d['performance_rating'], thresholds=thresholds
            )
            if res == 1:
                prediction_result = "✅ Eligible for Reward!"
                reward_type = msg
                details = _reward_details(msg)
            elif res == 0:
                prediction_result = f"❌ Not Eligible — {msg}"
                reward_type = "None"
                details = _reward_details("None")
            else:
                prediction_result = f"⚠️ {msg}"

    return render(request, 'dashboard/prediction.html', {
        'form': form, 'prediction_result': prediction_result,
        'reward_type': reward_type, 'details': details,
    })


def _reward_details(rt):
    mapping = {
        "Strategic Excellence Award": {"perks": ["₹50,000 Cash Bonus","Extra 5 Paid Leaves","CEO Recognition Letter","Company Stock Options"], "color":"#ffd700","icon":"fas fa-crown"},
        "Outstanding Performer": {"perks": ["₹30,000 Cash Bonus","Extra 3 Paid Leaves","Department Spotlight","Premium Parking"], "color":"#c0c0c0","icon":"fas fa-medal"},
        "High Achiever": {"perks": ["₹15,000 Gift Voucher","Conference Sponsorship","Skill Course","Team Lunch"], "color":"#cd7f32","icon":"fas fa-award"},
        "Rising Star": {"perks": ["₹5,000 Gift Card","Mentorship from Leadership","Priority Projects","LinkedIn Endorsement"], "color":"#4ecca3","icon":"fas fa-star"},
        "Spot Bonus": {"perks": ["₹10,000 Instant Bonus","Town Hall Appreciation"], "color":"#ff6b6b","icon":"fas fa-bolt"},
        "Team Leadership Award": {"perks": ["₹20,000 Cash Bonus","Leadership Workshop","Plaque & Certificate"], "color":"#6c5ce7","icon":"fas fa-users"},
        "Innovation Champion": {"perks": ["₹25,000 Innovation Fund","Patent Filing Support","Dedicated R&D Time"], "color":"#00cec9","icon":"fas fa-lightbulb"},
        "Mentorship Recognition": {"perks": ["₹10,000 Gift Voucher","Internal Blog Feature","Choice of Next Mentee"], "color":"#e17055","icon":"fas fa-chalkboard-teacher"},
    }
    return mapping.get(rt, {"perks": ["No perks — improve metrics to qualify."], "color":"#636e72","icon":"fas fa-times-circle"})


@csrf_exempt
def predict_api_view(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            res, msg = predict_reward_eligibility_util(
                int(data.get('experience_years', 0)),
                float(data.get('performance_rating', 0))
            )
            return JsonResponse({'eligible': res, 'reward_type': msg})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'POST only'}, status=405)
