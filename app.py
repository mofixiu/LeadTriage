import streamlit as st
import pandas as pd
import re

# --- DATA PARSING FUNCTIONS ---
def parse_budget(b_str):
    if pd.isna(b_str): return 0
    b = str(b_str).lower().replace('$', '').replace(',', '').replace('/mo', '').replace(' ', '')
    if 'tbd' in b or 'depends' in b: return 0
    if '-' in b:
        parts = b.split('-')
        b = parts[0]
        if 'k' not in b and 'k' in parts[1]: b += 'k'
    m = 1000 if 'k' in b else 1
    b = b.replace('k', '')
    try: return float(b) * m
    except: return 0

def parse_employees(e_str, notes):
    if not pd.isna(e_str):
        e = str(e_str).lower().replace('+', '').replace('~', '').replace(' ', '')
        if '-' in e: e = e.split('-')[0]
        try: return int(float(e))
        except: pass
    match = re.search(r'(\d+)\s*people', str(notes).lower())
    return int(match.group(1)) if match else 0

# --- CORE TRIAGE ENGINE ---
def process_leads(df):
    # Clean dates and deduplicate by email
    df['created_parsed'] = pd.to_datetime(df['created'], errors='coerce').fillna(pd.Timestamp('1900-01-01'))
    df = df.sort_values(by='created_parsed', ascending=False)
    df = df.dropna(subset=['email']).drop_duplicates(subset=['email'], keep='first')
    
    results, scores = [], []
    dkw = ['student', 'developer', 'looking for a role', 'looking for a job', 'cv', 'resume', 'hiring', 'not looking to buy', 'just learning', 'bootcamp', 'intern', 'freelancer']
    hkw = ['asap', 'approved', 'ready to', 'start next', 'urgent', 'timeline', 'implement now', 'soon as possible', 'ready', 'fast', 'priority', 'decision this month']
    mkw = ['curious', 'researching', 'comparing', 'evaluating', 'options', 'exploring', 'looking into', 'not sure']
    
    for _, row in df.iterrows():
        s = 0
        notes = str(row['notes']).lower() if not pd.isna(row['notes']) else ''
        
        # Immediate Disqualification
        if any(w in notes for w in dkw):
            results.append('Disqualified')
            scores.append(0)
            continue
            
        b = parse_budget(row['monthly_budget'])
        e = parse_employees(row['employees'], notes)
        
        # Fit Scoring
        if b >= 10000: s += 30
        elif b >= 5000: s += 20
        elif b >= 1000: s += 10
        
        if e >= 50: s += 20
        elif e >= 15: s += 15
        elif e > 0: s += 5
        
        # Intent Scoring
        if any(w in notes for w in hkw): s += 40
        elif any(w in notes for w in mkw): s += 15
        if len(notes) > 60: s += 10
            
        scores.append(s)
        
        # Categorization
        if s >= 60: results.append('Contact Now')
        elif s >= 25: results.append('Nurture')
        else: results.append('Disqualified')
        
    df['Lead_Score'] = scores
    df['Recommendation'] = results
    return df.drop(columns=['created_parsed'])

# --- STREAMLIT UI ---
st.set_page_config(page_title="Automated Lead Triage System", layout="wide")
st.title("🚀 Lead Qualification & Triage System")
st.markdown("Upload a raw CSV of inbound leads to automatically clean, score, and categorize them.")

uploaded_file = st.file_uploader("Upload Lead Export (CSV)", type="csv")

if uploaded_file:
    df = pd.read_csv(uploaded_file)
    st.info(f"Loaded {len(df)} raw rows. Processing and deduplicating...")
    
    processed_df = process_leads(df)
    
    st.subheader("Triage Results")
    col1, col2, col3 = st.columns(3)
    counts = processed_df['Recommendation'].value_counts()
    col1.metric("🔥 Contact Now", counts.get('Contact Now', 0))
    col2.metric("🌱 Nurture", counts.get('Nurture', 0))
    col3.metric("🚫 Disqualified", counts.get('Disqualified', 0))
    
    st.dataframe(processed_df)
    
    # Download Button
    csv = processed_df.to_csv(index=False).encode('utf-8')
    st.download_button("Download Triaged Leads (CSV)", data=csv, file_name="triaged_leads.csv", mime="text/csv")