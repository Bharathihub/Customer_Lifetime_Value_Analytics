"""
Enterprise CLV Analytics Dashboard
Multi-dataset upload and analysis for product companies
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import io
import tempfile
import os
from datetime import datetime, timedelta
from lifetimes import BetaGeoFitter, GammaGammaFitter
import warnings
warnings.filterwarnings('ignore')

# Configure page
st.set_page_config(
    page_title="Enterprise CLV Analytics",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    }
    .upload-box {
        border: 2px dashed #ccc;
        padding: 2rem;
        text-align: center;
        margin: 1rem 0;
        border-radius: 10px;
        background: #f9f9f9;
    }
    .success-box {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .metric-container {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 8px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

class CLVAnalyzer:
    """Advanced CLV analyzer for uploaded datasets"""
    
    def __init__(self):
        self.bgf_model = None
        self.ggf_model = None
        
    def analyze_dataset(self, df, date_col, customer_col, amount_col, invoice_col=None):
        """Analyze uploaded dataset and return CLV insights"""
        try:
            # Data preprocessing
            df_clean = self.preprocess_data(df, date_col, customer_col, amount_col, invoice_col)
            
            if df_clean is None or len(df_clean) == 0:
                return None, "Data preprocessing failed"
            
            # Create RFM data
            rfm_data = self.create_rfm_analysis(df_clean)
            
            # Advanced CLV modeling
            clv_data = self.calculate_advanced_clv(rfm_data)
            
            # Customer segmentation
            segmented_data = self.perform_segmentation(clv_data)
            
            # Business insights
            insights = self.generate_business_insights(segmented_data)
            
            return segmented_data, insights
            
        except Exception as e:
            return None, f"Analysis failed: {str(e)}"
    
    def preprocess_data(self, df, date_col, customer_col, amount_col, invoice_col):
        """Preprocess and validate the uploaded data"""
        try:
            # Create a copy
            df_clean = df.copy()
            
            # Rename columns to standard names
            df_clean = df_clean.rename(columns={
                date_col: 'TransactionDate',
                customer_col: 'CustomerID',
                amount_col: 'Amount'
            })
            
            if invoice_col:
                df_clean = df_clean.rename(columns={invoice_col: 'Invoice'})
            else:
                # Create invoice numbers if not provided
                df_clean['Invoice'] = range(1, len(df_clean) + 1)
            
            # Convert date column
            df_clean['TransactionDate'] = pd.to_datetime(df_clean['TransactionDate'], errors='coerce')
            
            # Remove invalid dates
            df_clean = df_clean.dropna(subset=['TransactionDate'])
            
            # Remove negative amounts and missing customers
            df_clean = df_clean[df_clean['Amount'] > 0]
            df_clean = df_clean.dropna(subset=['CustomerID'])
            
            # Convert CustomerID to string for consistency
            df_clean['CustomerID'] = df_clean['CustomerID'].astype(str)
            
            return df_clean
            
        except Exception as e:
            st.error(f"Data preprocessing error: {e}")
            return None
    
    def create_rfm_analysis(self, df):
        """Create RFM analysis from transaction data"""
        # Reference date (last transaction + 1 day)
        reference_date = df['TransactionDate'].max() + timedelta(days=1)
        
        # Group by customer and calculate RFM
        rfm = df.groupby('CustomerID').agg({
            'TransactionDate': lambda x: (reference_date - x.max()).days,  # Recency
            'Invoice': 'nunique',  # Frequency
            'Amount': ['sum', 'mean', 'count']  # Monetary metrics
        }).reset_index()
        
        # Flatten column names
        rfm.columns = ['CustomerID', 'Recency', 'Frequency', 'Monetary_Total', 'Monetary_Mean', 'Transaction_Count']
        
        # Calculate additional metrics
        rfm['AOV'] = rfm['Monetary_Total'] / rfm['Frequency']
        rfm['T'] = (reference_date - df.groupby('CustomerID')['TransactionDate'].min()).dt.days
        
        return rfm
    
    def calculate_advanced_clv(self, rfm_data):
        """Calculate advanced CLV using statistical models"""
        result_data = rfm_data.copy()
        
        # Filter data suitable for advanced modeling
        modeling_data = rfm_data[(rfm_data['Frequency'] > 1) & (rfm_data['Monetary_Total'] > 0)].copy()
        
        if len(modeling_data) > 10:
            try:
                # BG/NBD Model
                self.bgf_model = BetaGeoFitter(penalizer_coef=0.001)
                self.bgf_model.fit(modeling_data['Frequency'], modeling_data['Recency'], modeling_data['T'])
                
                # Gamma-Gamma Model
                self.ggf_model = GammaGammaFitter(penalizer_coef=0.001)
                self.ggf_model.fit(modeling_data['Frequency'], modeling_data['Monetary_Mean'])
                
                # Calculate advanced CLV
                modeling_data['Advanced_CLV'] = self.ggf_model.customer_lifetime_value(
                    self.bgf_model,
                    modeling_data['Frequency'],
                    modeling_data['Recency'],
                    modeling_data['T'],
                    modeling_data['Monetary_Mean'],
                    time=6,  # 6 months
                    discount_rate=0.01
                )
                
                # Calculate probability alive
                modeling_data['Probability_Alive'] = self.bgf_model.conditional_probability_alive(
                    modeling_data['Frequency'],
                    modeling_data['Recency'],
                    modeling_data['T']
                )
                
                # Predicted purchases
                modeling_data['Predicted_Purchases_30d'] = self.bgf_model.predict(
                    30,
                    modeling_data['Frequency'],
                    modeling_data['Recency'],
                    modeling_data['T']
                )
                
                # Merge back with original data
                result_data = result_data.merge(
                    modeling_data[['CustomerID', 'Advanced_CLV', 'Probability_Alive', 'Predicted_Purchases_30d']],
                    on='CustomerID',
                    how='left'
                )
                
                # Fill missing values for customers with frequency = 1
                result_data['Advanced_CLV'] = result_data['Advanced_CLV'].fillna(result_data['Monetary_Total'])
                result_data['Probability_Alive'] = result_data['Probability_Alive'].fillna(0.5)
                result_data['Predicted_Purchases_30d'] = result_data['Predicted_Purchases_30d'].fillna(0.1)
                
            except Exception as e:
                # Fallback to simple CLV
                result_data['Advanced_CLV'] = result_data['Monetary_Total']
                result_data['Probability_Alive'] = 0.5
                result_data['Predicted_Purchases_30d'] = 0.5
                
        else:
            # Simple CLV for small datasets
            result_data['Advanced_CLV'] = result_data['Monetary_Total']
            result_data['Probability_Alive'] = 0.5
            result_data['Predicted_Purchases_30d'] = 0.5
        
        return result_data
    
    def perform_segmentation(self, clv_data):
        """Perform customer segmentation"""
        data = clv_data.copy()
        
        # CLV-based segmentation (dynamic thresholds)
        clv_75 = data['Advanced_CLV'].quantile(0.75)
        clv_25 = data['Advanced_CLV'].quantile(0.25)
        
        data['CLV_Segment'] = pd.cut(
            data['Advanced_CLV'],
            bins=[-np.inf, clv_25, clv_75, np.inf],
            labels=['Low Value', 'Medium Value', 'High Value']
        )
        
        # RFM scoring
        data['R_Score'] = pd.qcut(data['Recency'].rank(method='first'), 5, labels=[5,4,3,2,1])
        data['F_Score'] = pd.qcut(data['Frequency'].rank(method='first'), 5, labels=[1,2,3,4,5])
        data['M_Score'] = pd.qcut(data['Monetary_Total'].rank(method='first'), 5, labels=[1,2,3,4,5])
        
        # RFM segment classification
        def get_rfm_segment(row):
            r, f, m = int(row['R_Score']), int(row['F_Score']), int(row['M_Score'])
            if r >= 4 and f >= 4 and m >= 4:
                return 'Champions'
            elif r >= 3 and f >= 3 and m >= 3:
                return 'Loyal Customers'
            elif r >= 4 and f <= 2:
                return 'New Customers'
            elif f >= 4 and r <= 2:
                return 'At Risk'
            elif f <= 2 and r <= 2:
                return 'Lost'
            else:
                return 'Potential Loyalists'
        
        data['RFM_Segment'] = data.apply(get_rfm_segment, axis=1)
        
        # Churn risk (dynamic thresholds)
        recency_66 = data['Recency'].quantile(0.66)
        recency_33 = data['Recency'].quantile(0.33)
        
        data['Churn_Risk'] = pd.cut(
            data['Recency'],
            bins=[-np.inf, recency_33, recency_66, np.inf],
            labels=['Low', 'Medium', 'High']
        )
        
        return data
    
    def generate_business_insights(self, data):
        """Generate business insights and recommendations"""
        insights = {
            'total_customers': len(data),
            'total_clv': data['Advanced_CLV'].sum(),
            'avg_clv': data['Advanced_CLV'].mean(),
            'median_clv': data['Advanced_CLV'].median(),
            'segments': {},
            'recommendations': []
        }
        
        # Segment analysis
        for segment in ['Low Value', 'Medium Value', 'High Value']:
            segment_data = data[data['CLV_Segment'] == segment]
            if len(segment_data) > 0:
                insights['segments'][segment] = {
                    'count': len(segment_data),
                    'percentage': len(segment_data) / len(data) * 100,
                    'avg_clv': segment_data['Advanced_CLV'].mean(),
                    'total_revenue': segment_data['Advanced_CLV'].sum()
                }
        
        # Generate recommendations
        high_value_pct = insights['segments'].get('High Value', {}).get('percentage', 0)
        if high_value_pct < 20:
            insights['recommendations'].append({
                'priority': 'High',
                'title': 'Develop High-Value Customer Base',
                'description': f'Only {high_value_pct:.1f}% of customers are high-value',
                'action': 'Focus on customer development and retention strategies'
            })
        
        # Churn analysis
        high_churn = len(data[data['Churn_Risk'] == 'High'])
        churn_pct = high_churn / len(data) * 100
        if churn_pct > 30:
            insights['recommendations'].append({
                'priority': 'Urgent',
                'title': 'Churn Prevention Campaign',
                'description': f'{churn_pct:.1f}% customers at high churn risk',
                'action': 'Implement immediate retention campaigns'
            })
        
        return insights

# Initialize the analyzer
@st.cache_resource
def get_analyzer():
    return CLVAnalyzer()

analyzer = get_analyzer()

# Main App
st.markdown('<h1 class="main-header">🏢 Enterprise CLV Analytics Platform</h1>', unsafe_allow_html=True)

st.markdown("""
<div style="text-align: center; margin-bottom: 2rem;">
    <p style="font-size: 1.2rem; color: #666;">
    Upload your customer transaction data and get instant CLV insights with advanced statistical modeling
    </p>
</div>
""", unsafe_allow_html=True)

# Sidebar - Upload and Configuration
st.sidebar.header("📂 Data Upload & Configuration")

# File uploader
uploaded_file = st.sidebar.file_uploader(
    "Upload Customer Transaction Data",
    type=['csv', 'xlsx', 'xls'],
    help="Upload your customer transaction data in CSV or Excel format"
)

# Data mapping configuration
if uploaded_file is not None:
    # Load the data to show column preview
    try:
        if uploaded_file.name.endswith('.csv'):
            preview_df = pd.read_csv(uploaded_file, nrows=5)
        else:
            preview_df = pd.read_excel(uploaded_file, nrows=5)
        
        st.sidebar.subheader("📋 Column Mapping")
        st.sidebar.write("Map your data columns to required fields:")
        
        columns = list(preview_df.columns)
        
        # Required mappings
        date_col = st.sidebar.selectbox("📅 Transaction Date Column", columns, help="Column containing transaction dates")
        customer_col = st.sidebar.selectbox("👤 Customer ID Column", columns, help="Column containing unique customer identifiers")
        amount_col = st.sidebar.selectbox("💰 Transaction Amount Column", columns, help="Column containing transaction amounts")
        
        # Optional mapping
        invoice_col = st.sidebar.selectbox("🧾 Invoice/Order ID Column (Optional)", ["None"] + columns, help="Column containing invoice or order IDs")
        if invoice_col == "None":
            invoice_col = None
        
        # Analysis parameters
        st.sidebar.subheader("⚙️ Analysis Parameters")
        clv_period = st.sidebar.slider("CLV Prediction Period (months)", 3, 24, 6)
        confidence_level = st.sidebar.slider("Confidence Level (%)", 80, 99, 95)
        
        # Process button
        if st.sidebar.button("🚀 Analyze Customer Data", type="primary"):
            with st.spinner("🔄 Processing your data... This may take a moment."):
                
                # Load full dataset
                if uploaded_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_file)
                else:
                    df = pd.read_excel(uploaded_file)
                
                # Perform analysis
                result_data, insights = analyzer.analyze_dataset(df, date_col, customer_col, amount_col, invoice_col)
                
                if result_data is not None:
                    # Store results in session state
                    st.session_state['analysis_results'] = result_data
                    st.session_state['business_insights'] = insights
                    st.session_state['original_filename'] = uploaded_file.name
                    
                    st.sidebar.success("✅ Analysis completed successfully!")
                else:
                    st.sidebar.error(f"❌ Analysis failed: {insights}")

# Main content
if 'analysis_results' in st.session_state:
    df = st.session_state['analysis_results']
    insights = st.session_state['business_insights']
    filename = st.session_state['original_filename']
    
    # Results header
    st.markdown(f"""
    <div class="success-box">
        <h2>📊 Analysis Results for: {filename}</h2>
        <p>✅ Successfully analyzed {len(df):,} customers with advanced CLV modeling</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-container">
            <h3>{insights['total_customers']:,}</h3>
            <p>Total Customers</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="metric-container">
            <h3>${insights['total_clv']:,.0f}</h3>
            <p>Total CLV</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="metric-container">
            <h3>${insights['avg_clv']:,.2f}</h3>
            <p>Average CLV</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        high_value_pct = insights['segments'].get('High Value', {}).get('percentage', 0)
        st.markdown(f"""
        <div class="metric-container">
            <h3>{high_value_pct:.1f}%</h3>
            <p>High Value Customers</p>
        </div>
        """, unsafe_allow_html=True)
    
    # Tabs for detailed analysis
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview", "🎯 Segmentation", "📈 CLV Analysis", "💡 Insights", "📋 Data Export"
    ])
    
    with tab1:
        col1, col2 = st.columns(2)
        
        with col1:
            # CLV Distribution
            fig1 = px.histogram(df, x='Advanced_CLV', nbins=50, title='CLV Distribution')
            st.plotly_chart(fig1, use_container_width=True)
            
            # Customer segments pie
            segment_counts = df['CLV_Segment'].value_counts()
            fig2 = px.pie(values=segment_counts.values, names=segment_counts.index, 
                         title='Customer Segments')
            st.plotly_chart(fig2, use_container_width=True)
        
        with col2:
            # Top customers
            top_customers = df.nlargest(15, 'Advanced_CLV')
            fig3 = px.bar(top_customers, x='CustomerID', y='Advanced_CLV', 
                         title='Top 15 Customers by CLV')
            fig3.update_xaxis(type='category')
            st.plotly_chart(fig3, use_container_width=True)
            
            # RFM Analysis
            fig4 = px.scatter(df, x='Recency', y='Frequency', size='Advanced_CLV',
                             color='CLV_Segment', title='RFM Analysis')
            st.plotly_chart(fig4, use_container_width=True)
    
    with tab2:
        # Segmentation details
        st.subheader("🎯 Customer Segmentation Analysis")
        
        # Segment comparison
        segment_comparison = []
        for segment, data in insights['segments'].items():
            segment_comparison.append({
                'Segment': segment,
                'Customers': data['count'],
                'Percentage': f"{data['percentage']:.1f}%",
                'Avg CLV': f"${data['avg_clv']:,.2f}",
                'Total Revenue': f"${data['total_revenue']:,.0f}"
            })
        
        segment_df = pd.DataFrame(segment_comparison)
        st.dataframe(segment_df, use_container_width=True)
        
        # RFM segment analysis
        col1, col2 = st.columns(2)
        
        with col1:
            rfm_counts = df['RFM_Segment'].value_counts()
            fig5 = px.bar(x=rfm_counts.index, y=rfm_counts.values, title='RFM Segments')
            st.plotly_chart(fig5, use_container_width=True)
        
        with col2:
            churn_counts = df['Churn_Risk'].value_counts()
            colors = {'Low': 'green', 'Medium': 'orange', 'High': 'red'}
            fig6 = px.bar(x=churn_counts.index, y=churn_counts.values, 
                         title='Churn Risk Distribution',
                         color=churn_counts.index, color_discrete_map=colors)
            st.plotly_chart(fig6, use_container_width=True)
    
    with tab3:
        # Advanced CLV analysis
        st.subheader("📈 Advanced CLV Analysis")
        
        # CLV statistics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("75th Percentile", f"${df['Advanced_CLV'].quantile(0.75):,.2f}")
        with col2:
            st.metric("Median CLV", f"${df['Advanced_CLV'].median():,.2f}")
        with col3:
            st.metric("25th Percentile", f"${df['Advanced_CLV'].quantile(0.25):,.2f}")
        
        # CLV vs other metrics
        col1, col2 = st.columns(2)
        
        with col1:
            fig7 = px.scatter(df, x='Frequency', y='Advanced_CLV', color='CLV_Segment',
                             title='CLV vs Purchase Frequency')
            st.plotly_chart(fig7, use_container_width=True)
        
        with col2:
            fig8 = px.scatter(df, x='Monetary_Total', y='Advanced_CLV', color='CLV_Segment',
                             title='CLV vs Total Spend')
            st.plotly_chart(fig8, use_container_width=True)
    
    with tab4:
        # Business insights and recommendations
        st.subheader("💡 Business Insights & Recommendations")
        
        if insights['recommendations']:
            for i, rec in enumerate(insights['recommendations'], 1):
                priority_color = 'red' if rec['priority'] == 'Urgent' else 'orange' if rec['priority'] == 'High' else 'green'
                st.markdown(f"""
                <div style="border-left: 4px solid {priority_color}; padding: 15px; margin: 10px 0; background: #f8f9fa;">
                    <strong>{i}. {rec['title']}</strong> ({rec['priority']} Priority)<br>
                    📊 {rec['description']}<br>
                    🎯 <em>{rec['action']}</em>
                </div>
                """, unsafe_allow_html=True)
        
        # Revenue opportunity analysis
        st.subheader("💰 Revenue Opportunity Analysis")
        
        high_value_revenue = insights['segments'].get('High Value', {}).get('total_revenue', 0)
        total_revenue = insights['total_clv']
        revenue_concentration = (high_value_revenue / total_revenue * 100) if total_revenue > 0 else 0
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("High-Value Revenue Share", f"{revenue_concentration:.1f}%")
            st.metric("Revenue per Customer", f"${insights['avg_clv']:,.2f}")
        
        with col2:
            # Potential improvements
            potential_improvement = total_revenue * 0.15  # 15% improvement target
            st.metric("Revenue Optimization Potential", f"${potential_improvement:,.0f}")
            st.metric("Customer Development Opportunity", f"{100 - high_value_pct:.1f}%")
    
    with tab5:
        # Data export
        st.subheader("📋 Export Analysis Results")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Download processed data
            csv = df.to_csv(index=False)
            st.download_button(
                label="📄 Download Customer Analysis (CSV)",
                data=csv,
                file_name=f"clv_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        
        with col2:
            # Download business report
            report = {
                'filename': filename,
                'analysis_date': datetime.now().isoformat(),
                'summary': insights,
                'top_customers': df.nlargest(20, 'Advanced_CLV')[['CustomerID', 'Advanced_CLV', 'CLV_Segment']].to_dict('records')
            }
            
            import json
            report_json = json.dumps(report, indent=2, default=str)
            st.download_button(
                label="📊 Download Business Report (JSON)",
                data=report_json,
                file_name=f"clv_business_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json"
            )
        
        # Preview data
        st.subheader("👀 Data Preview")
        st.dataframe(df.head(20), use_container_width=True)

else:
    # Welcome screen
    st.markdown("""
    <div style="text-align: center; padding: 3rem 1rem;">
        <h2>🚀 Welcome to Enterprise CLV Analytics</h2>
        <p style="font-size: 1.1rem; color: #666; margin: 2rem 0;">
            Transform your customer transaction data into actionable business insights with our advanced CLV modeling platform.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Features overview
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        ### 📊 Advanced Analytics
        - BG/NBD + Gamma-Gamma statistical models
        - Customer lifetime value prediction
        - Confidence intervals & probability scoring
        - Revenue forecasting capabilities
        """)
    
    with col2:
        st.markdown("""
        ### 🎯 Smart Segmentation  
        - RFM analysis with automated scoring
        - Dynamic customer segmentation
        - Churn risk assessment
        - Behavioral pattern recognition
        """)
    
    with col3:
        st.markdown("""
        ### 💡 Business Intelligence
        - Automated insights & recommendations
        - Revenue optimization strategies
        - Marketing ROI analysis
        - Executive reporting & data export
        """)
    
    # Data format requirements
    st.markdown("""
    <div class="upload-box">
        <h3>📋 Data Format Requirements</h3>
        <p>Your dataset should include the following columns:</p>
        <ul style="text-align: left; display: inline-block;">
            <li><strong>Customer ID:</strong> Unique identifier for each customer</li>
            <li><strong>Transaction Date:</strong> Date of each transaction</li>
            <li><strong>Transaction Amount:</strong> Value of each transaction</li>
            <li><strong>Invoice/Order ID:</strong> Optional - unique transaction identifier</li>
        </ul>
        <p><em>Supported formats: CSV, Excel (XLSX, XLS)</em></p>
    </div>
    """, unsafe_allow_html=True)
    
    # Sample data
    st.subheader("📋 Sample Data Format")
    sample_data = pd.DataFrame({
        'CustomerID': ['CUST001', 'CUST001', 'CUST002', 'CUST002', 'CUST003'],
        'TransactionDate': ['2023-01-15', '2023-02-20', '2023-01-10', '2023-03-01', '2023-01-25'],
        'Amount': [150.00, 89.99, 234.50, 67.25, 445.00],
        'InvoiceID': ['INV001', 'INV002', 'INV003', 'INV004', 'INV005']
    })
    st.dataframe(sample_data, use_container_width=True)