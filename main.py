import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image
import time
import matplotlib.pyplot as plt
from io import BytesIO

# LOAD DATA

url = f'https://docs.google.com/spreadsheets/d/1v3ses7ayvV0un5Qu5bAUYmVjn7EZ9hdGFti8DwGopXg/export?format=csv&gid=0&t={int(time.time())}'
df = pd.read_csv(
    url,
    skiprows=7,
    usecols=['Date', 'Mine_1', 'Mine_2', 'Mine_3']
)
df['Date'] = pd.to_datetime(df['Date'], format='%d.%m.%Y')
for col in ['Mine_1', 'Mine_2', 'Mine_3']:
    df[col] = (
        df[col]
        .astype(str)
        .str.replace(',', '.')
    )
    df[col] = pd.to_numeric(df[col], errors='coerce')

df = df.sort_values('Date')

df['Total'] = df[['Mine_1', 'Mine_2', 'Mine_3']].sum(axis=1)

# UI

st.title('Mine Dashboard')

mine = st.selectbox('Choose mine', ['Mine_1', 'Mine_2', 'Mine_3', 'Total'])

method = st.selectbox(
    'Anomaly method',
    ['IQR', 'Z-score', 'Rolling', 'Grubbs']
)

chart_type = st.selectbox('Chart type', ['Line', 'Bar', 'Stacked'])
degree = st.selectbox('Trend degree', [1, 2, 3, 4])

# parameters
z_threshold = st.slider('Z-score threshold', 1.0, 5.0, 3.0)
iqr_k = st.slider('IQR multiplier', 1.0, 3.0, 1.5)
window = st.slider('Rolling window', 2, 10, 3)
rolling_percent = st.slider('Rolling deviation (%)', 10, 100, 30)

data = df[mine]

# STATISTICS

mean = data.mean()
std = data.std()
median = data.median()

q1 = data.quantile(0.25)
q3 = data.quantile(0.75)
iqr = q3 - q1

st.write('### Statistics')
st.write('Mean:', round(mean, 2))
st.write('Std:', round(std, 2))
st.write('Median:', round(median, 2))
st.write('IQR:', round(iqr, 2))


# ANOMALIES

df['anomaly'] = False

# IQR
if method == 'IQR':
    lower = q1 - iqr_k * iqr
    upper = q3 + iqr_k * iqr
    df['anomaly'] = (data < lower) | (data > upper)

# Z-score
elif method == 'Z-score':
    z = (data - mean) / std
    df['anomaly'] = abs(z) > z_threshold

# Rolling
elif method == 'Rolling':
    rolling_mean = data.rolling(window).mean()
    deviation = (data - rolling_mean) / rolling_mean * 100
    df['anomaly'] = abs(deviation) > rolling_percent

# Grubbs
elif method == 'Grubbs':
    G = abs(data - mean) / std
    threshold = G.max() * 0.9
    df['anomaly'] = G > threshold


# GRAPH

if chart_type == 'Line':
    fig = px.line(df, x='Date', y=mine)

elif chart_type == 'Bar':
    fig = px.bar(df, x='Date', y=mine)

else:  # Stacked
    fig = px.area(
        df,
        x='Date',
        y=['Mine_1', 'Mine_2', 'Mine_3']
    )

# highlight anomalies
anomalies = df[df['anomaly']]

fig.add_scatter(
    x=anomalies['Date'],
    y=anomalies[mine],
    mode='markers',
    name='Anomalies'
)

# trend
x = np.arange(len(data))
coef = np.polyfit(x, data, degree)
trend = np.poly1d(coef)(x)

fig.add_scatter(x=df['Date'], y=trend, name='Trend')

st.plotly_chart(fig)


# PDF REPORT

def generate_pdf():
    buffer = BytesIO()

    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()

    content = []
    content.append(Paragraph('Mine Production Report', styles['Title']))
    content.append(Paragraph(f'Mean: {round(mean,2)}', styles['Normal']))
    content.append(Paragraph(f'Std: {round(std,2)}', styles['Normal']))
    content.append(Paragraph(f'Median: {round(median,2)}', styles['Normal']))
    content.append(Paragraph(f'IQR: {round(iqr,2)}', styles['Normal']))
    content.append(Paragraph('Anomalies:', styles['Heading2']))

    if anomalies.empty:
        content.append(Paragraph('No anomalies detected', styles['Normal']))

    for _, row in anomalies.iterrows():
        content.append(Paragraph(
            f'Date: {row["Date"].strftime("%d.%m.%Y")}', styles['Normal']
        ))
        content.append(Paragraph(
            f'Value: {row[mine]}', styles['Normal']
        ))
        content.append(Paragraph(
            f'Method: {method}', styles['Normal']
        ))
        content.append(Paragraph('----------------', styles['Normal']))

    plt.figure()
    plt.plot(df['Date'], df[mine])
    plt.scatter(anomalies['Date'], anomalies[mine])
    plt.xticks(rotation=45)

    plt.savefig('chart.png', bbox_inches='tight')
    plt.close()

    content.append(Image('chart.png'))

    doc.build(content)

    buffer.seek(0)
    return buffer

pdf_file = generate_pdf()

st.download_button(
    label='Download PDF',
    data=pdf_file,
    file_name='report.pdf',
    mime='application/pdf'
)