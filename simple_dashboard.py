"""
Simple CLV Dashboard - Quick Test Version
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Configure page
st.set_page_config(page_title="CLV Analytics Dashboard", page_icon="📊", layout="wide")

st.title("🎯 Customer Lifetime Value Analytics Dashboard")

# Load data
@st.cache_data
def load_data():
    try:
        df = pd.read_csv('outputs/advanced_clv_complete_analysis.csv')
        return df
    except:
        st.error("No analysis data found. Please run the CLV system first!")
        return None

df = load_data()

if df is not None:
    # Sidebar - Dashboard Controls
    st.sidebar.header("🎛️ Dashboard Controls")
    
    # Filter by CLV Segment
    st.sidebar.subheader("Filter by CLV Segment")
    clv_segments = ['All'] + list(df['CLV_Segment'].unique())
    selected_clv_segment = st.sidebar.selectbox("", clv_segments)
    
    # Filter by Churn Risk
    st.sidebar.subheader("Filter by Churn Risk") 
    churn_risks = ['All'] + list(df['Churn_Risk'].unique())
    selected_churn_risk = st.sidebar.selectbox("", churn_risks, key="churn_filter")
    
    # Apply filters
    filtered_df = df.copy()
    if selected_clv_segment != 'All':
        filtered_df = filtered_df[filtered_df['CLV_Segment'] == selected_clv_segment]
    if selected_churn_risk != 'All':
        filtered_df = filtered_df[filtered_df['Churn_Risk'] == selected_churn_risk]
    
    # Sidebar metrics (filtered)
    st.sidebar.header("📊 Key Metrics")
    st.sidebar.metric("Total Customers", f"{len(filtered_df):,}")
    st.sidebar.metric("Avg CLV", f"${filtered_df['Advanced_CLV'].mean():,.2f}")
    st.sidebar.metric("Total Revenue", f"${filtered_df['Advanced_CLV'].sum():,.0f}")
    
    if len(filtered_df) != len(df):
        st.sidebar.info(f"Showing {len(filtered_df):,} of {len(df):,} customers")
    
    # Main dashboard - use filtered data
    col1, col2 = st.columns(2)
    
    with col1:
        # CLV Distribution
        fig1 = px.histogram(filtered_df, x='Advanced_CLV', nbins=30, 
                           title='CLV Distribution',
                           labels={'Advanced_CLV': 'Customer Lifetime Value'})
        st.plotly_chart(fig1, use_container_width=True)
        
        # Segment Analysis
        segment_counts = filtered_df['CLV_Segment'].value_counts()
        fig2 = px.pie(values=segment_counts.values, names=segment_counts.index,
                      title='Customer Segments Distribution')
        st.plotly_chart(fig2, use_container_width=True)
    
    with col2:
        # Top Customers
        top_customers = filtered_df.nlargest(10, 'Advanced_CLV')
        fig3 = px.bar(top_customers, x='CustomerID', y='Advanced_CLV',
                      title='Top 10 Customers by CLV',
                      labels={'CustomerID': 'Customer ID', 'Advanced_CLV': 'CLV ($)'})
        fig3.update_layout(xaxis={'type': 'category'})
        st.plotly_chart(fig3, use_container_width=True)
        
        # Churn Risk
        churn_counts = filtered_df['Churn_Risk'].value_counts()
        colors = {'Low': 'green', 'Medium': 'orange', 'High': 'red'}
        fig4 = px.bar(x=churn_counts.index, y=churn_counts.values,
                      title='Churn Risk Distribution',
                      color=churn_counts.index,
                      color_discrete_map=colors)
        st.plotly_chart(fig4, use_container_width=True)
    
    # Data table - filtered
    st.subheader("📋 Customer Analysis Data")
    st.dataframe(filtered_df.head(20), use_container_width=True)
    
    # Summary info
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Customers", f"{len(filtered_df):,}")
    with col2:
        st.metric("Average CLV", f"${filtered_df['Advanced_CLV'].mean():,.2f}")
    with col3:
        st.metric("Total Revenue", f"${filtered_df['Advanced_CLV'].sum():,.0f}")
    with col4:
        high_value_pct = (len(filtered_df[filtered_df['CLV_Segment'] == 'High Value']) / len(filtered_df) * 100) if len(filtered_df) > 0 else 0
        st.metric("High Value %", f"{high_value_pct:.1f}%")
    
    st.success(f"✅ Advanced CLV Analytics Dashboard - Showing {len(filtered_df):,} customers")

else:
    st.info("👆 Please run `python advanced_clv_working.py` first to generate analysis data.")