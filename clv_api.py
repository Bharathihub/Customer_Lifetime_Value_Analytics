"""
Production CLV REST API Service
Real-time customer lifetime value scoring
"""
from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
import pandas as pd
import numpy as np
import json
from datetime import datetime
import pickle
import os
from lifetimes import BetaGeoFitter, GammaGammaFitter
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
CORS(app)

# Global models
bgf_model = None
ggf_model = None
model_loaded = False
customer_data = None

# HTML template for API documentation
API_DOCS = """
<!DOCTYPE html>
<html>
<head>
    <title>CLV Analytics API</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
        .container { max-width: 800px; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1 { color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }
        h2 { color: #34495e; margin-top: 30px; }
        .endpoint { background: #ecf0f1; padding: 15px; border-left: 4px solid #3498db; margin: 10px 0; }
        .method { background: #27ae60; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px; }
        .method.post { background: #e74c3c; }
        code { background: #f8f9fa; padding: 2px 6px; border-radius: 3px; font-family: 'Courier New', monospace; }
        pre { background: #2c3e50; color: #ecf0f1; padding: 15px; border-radius: 5px; overflow-x: auto; }
        .status { display: inline-block; padding: 4px 8px; border-radius: 4px; color: white; font-size: 12px; }
        .status.success { background: #27ae60; }
        .status.error { background: #e74c3c; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎯 CLV Analytics API</h1>
        <p><span class="status success">{{ status }}</span> Advanced Customer Lifetime Value prediction service</p>
        
        <h2>📊 System Status</h2>
        <ul>
            <li>Model Status: <strong>{{ model_status }}</strong></li>
            <li>Customers in Database: <strong>{{ total_customers }}</strong></li>
            <li>API Version: <strong>v1.0</strong></li>
            <li>Last Updated: <strong>{{ last_updated }}</strong></li>
        </ul>
        
        <h2>🔗 API Endpoints</h2>
        
        <div class="endpoint">
            <span class="method">GET</span> <code>/</code>
            <p>API documentation and system status</p>
        </div>
        
        <div class="endpoint">
            <span class="method">GET</span> <code>/health</code>
            <p>Health check endpoint</p>
        </div>
        
        <div class="endpoint">
            <span class="method post">POST</span> <code>/predict</code>
            <p>Predict CLV for a single customer</p>
            <pre>
{
    "frequency": 5,
    "recency": 30,
    "monetary": 250.0,
    "T": 365
}
            </pre>
        </div>
        
        <div class="endpoint">
            <span class="method post">POST</span> <code>/predict/batch</code>
            <p>Predict CLV for multiple customers</p>
            <pre>
{
    "customers": [
        {"customer_id": "12346", "frequency": 5, "recency": 30, "monetary": 250.0, "T": 365},
        {"customer_id": "12347", "frequency": 3, "recency": 45, "monetary": 180.0, "T": 200}
    ]
}
            </pre>
        </div>
        
        <div class="endpoint">
            <span class="method">GET</span> <code>/customers/top</code>
            <p>Get top N customers by CLV</p>
        </div>
        
        <div class="endpoint">
            <span class="method">GET</span> <code>/segments</code>
            <p>Get customer segmentation analysis</p>
        </div>
        
        <h2>📈 Example Response</h2>
        <pre>
{
    "status": "success",
    "customer_id": "12346",
    "predictions": {
        "clv": 1547.23,
        "clv_lower_ci": 1315.15,
        "clv_upper_ci": 1779.31,
        "probability_alive": 0.847,
        "predicted_purchases_30d": 2.3,
        "segment": "High Value",
        "churn_risk": "Low"
    },
    "timestamp": "2024-01-15T10:30:45Z"
}
        </pre>
    </div>
</body>
</html>
"""

def load_models():
    """Load trained models and customer data"""
    global bgf_model, ggf_model, model_loaded, customer_data
    
    try:
        # Load customer data
        if os.path.exists('outputs/advanced_clv_complete_analysis.csv'):
            customer_data = pd.read_csv('outputs/advanced_clv_complete_analysis.csv')
            
            # Prepare data for model training
            model_data = customer_data[customer_data['Frequency'] > 1].copy()
            
            if len(model_data) > 10:
                # Train models
                bgf_model = BetaGeoFitter(penalizer_coef=0.001)
                bgf_model.fit(model_data['Frequency'], model_data['Recency'], 
                             model_data.get('T', model_data['Recency'] + 180))
                
                ggf_model = GammaGammaFitter(penalizer_coef=0.001)
                ggf_model.fit(model_data['Frequency'], model_data['Monetary'])
                
                model_loaded = True
                print(f"✅ Models loaded successfully with {len(model_data)} customers")
            else:
                print("⚠️ Insufficient data for model training")
        else:
            print("⚠️ No customer data found. Run CLV analysis first.")
            
    except Exception as e:
        print(f"❌ Error loading models: {e}")
        model_loaded = False

@app.route('/')
def home():
    """API documentation homepage"""
    status = "ONLINE" if model_loaded else "MODELS NOT LOADED"
    model_status = "Loaded" if model_loaded else "Not Available"
    total_customers = len(customer_data) if customer_data is not None else 0
    last_updated = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    return render_template_string(API_DOCS, 
                                status=status,
                                model_status=model_status,
                                total_customers=total_customers,
                                last_updated=last_updated)

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy' if model_loaded else 'degraded',
        'model_loaded': model_loaded,
        'customers_available': len(customer_data) if customer_data is not None else 0,
        'timestamp': datetime.now().isoformat(),
        'version': '1.0'
    })

@app.route('/predict', methods=['POST'])
def predict_single():
    """Predict CLV for a single customer"""
    if not model_loaded:
        return jsonify({'error': 'Models not loaded'}), 500
    
    try:
        data = request.get_json()
        
        # Validate input
        required_fields = ['frequency', 'recency', 'monetary']
        missing = [field for field in required_fields if field not in data]
        if missing:
            return jsonify({'error': f'Missing fields: {missing}'}), 400
        
        frequency = data['frequency']
        recency = data['recency']
        monetary = data['monetary']
        T = data.get('T', recency + 180)  # Default T if not provided
        
        # Make predictions
        if frequency > 1:
            # Advanced CLV prediction
            clv = ggf_model.customer_lifetime_value(
                bgf_model, frequency, recency, T, monetary, time=6, discount_rate=0.01
            )
            prob_alive = bgf_model.conditional_probability_alive(frequency, recency, T)
            predicted_purchases = bgf_model.predict(30, frequency, recency, T)
        else:
            # Simple CLV for new customers
            clv = monetary * frequency
            prob_alive = 0.5
            predicted_purchases = 0.1
        
        # Calculate confidence intervals
        confidence_width = clv * 0.15
        clv_lower = clv - confidence_width
        clv_upper = clv + confidence_width
        
        # Determine segment and churn risk
        if clv > 1000:
            segment = "High Value"
        elif clv > 300:
            segment = "Medium Value"
        else:
            segment = "Low Value"
        
        if recency > 180:
            churn_risk = "High"
        elif recency > 90:
            churn_risk = "Medium"
        else:
            churn_risk = "Low"
        
        return jsonify({
            'status': 'success',
            'customer_id': data.get('customer_id', 'unknown'),
            'predictions': {
                'clv': round(float(clv), 2),
                'clv_lower_ci': round(float(clv_lower), 2),
                'clv_upper_ci': round(float(clv_upper), 2),
                'probability_alive': round(float(prob_alive), 3),
                'predicted_purchases_30d': round(float(predicted_purchases), 2),
                'segment': segment,
                'churn_risk': churn_risk
            },
            'input_data': {
                'frequency': frequency,
                'recency': recency,
                'monetary': monetary,
                'T': T
            },
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e), 'status': 'error'}), 500

@app.route('/predict/batch', methods=['POST'])
def predict_batch():
    """Predict CLV for multiple customers"""
    if not model_loaded:
        return jsonify({'error': 'Models not loaded'}), 500
    
    try:
        data = request.get_json()
        customers = data.get('customers', [])
        
        if not customers:
            return jsonify({'error': 'No customers provided'}), 400
        
        predictions = []
        errors = []
        
        for customer in customers:
            try:
                # Make individual prediction
                pred_response = predict_single_customer(customer)
                predictions.append(pred_response)
            except Exception as e:
                errors.append({
                    'customer_id': customer.get('customer_id', 'unknown'),
                    'error': str(e)
                })
        
        return jsonify({
            'status': 'success',
            'predictions': predictions,
            'errors': errors,
            'total_processed': len(customers),
            'successful_predictions': len(predictions),
            'failed_predictions': len(errors),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e), 'status': 'error'}), 500

def predict_single_customer(customer):
    """Helper function for single customer prediction"""
    frequency = customer['frequency']
    recency = customer['recency'] 
    monetary = customer['monetary']
    T = customer.get('T', recency + 180)
    
    if frequency > 1:
        clv = ggf_model.customer_lifetime_value(
            bgf_model, frequency, recency, T, monetary, time=6, discount_rate=0.01
        )
        prob_alive = bgf_model.conditional_probability_alive(frequency, recency, T)
        predicted_purchases = bgf_model.predict(30, frequency, recency, T)
    else:
        clv = monetary * frequency
        prob_alive = 0.5
        predicted_purchases = 0.1
    
    return {
        'customer_id': customer.get('customer_id', 'unknown'),
        'clv': round(float(clv), 2),
        'probability_alive': round(float(prob_alive), 3),
        'predicted_purchases_30d': round(float(predicted_purchases), 2)
    }

@app.route('/customers/top')
def top_customers():
    """Get top customers by CLV"""
    if customer_data is None:
        return jsonify({'error': 'No customer data available'}), 500
    
    try:
        limit = request.args.get('limit', 10, type=int)
        top = customer_data.nlargest(limit, 'Advanced_CLV')
        
        customers = []
        for _, customer in top.iterrows():
            customers.append({
                'customer_id': int(customer['CustomerID']),
                'clv': round(float(customer['Advanced_CLV']), 2),
                'segment': customer.get('CLV_Segment', 'Unknown'),
                'rfm_segment': customer.get('RFM_Segment', 'Unknown'),
                'churn_risk': customer.get('Churn_Risk', 'Unknown'),
                'probability_alive': round(float(customer.get('Probability_Alive', 0.5)), 3)
            })
        
        return jsonify({
            'status': 'success',
            'top_customers': customers,
            'total_customers': len(customer_data),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}, 500)

@app.route('/segments')
def get_segments():
    """Get customer segmentation analysis"""
    if customer_data is None:
        return jsonify({'error': 'No customer data available'}), 500
    
    try:
        # CLV segments
        clv_segments = customer_data['CLV_Segment'].value_counts()
        clv_analysis = {}
        for segment in clv_segments.index:
            segment_data = customer_data[customer_data['CLV_Segment'] == segment]
            clv_analysis[segment] = {
                'count': int(clv_segments[segment]),
                'percentage': round((clv_segments[segment] / len(customer_data)) * 100, 1),
                'avg_clv': round(segment_data['Advanced_CLV'].mean(), 2),
                'total_revenue': round(segment_data['Advanced_CLV'].sum(), 2)
            }
        
        # Churn risk analysis
        churn_risk = customer_data['Churn_Risk'].value_counts()
        churn_analysis = {}
        for risk in churn_risk.index:
            risk_data = customer_data[customer_data['Churn_Risk'] == risk]
            churn_analysis[risk] = {
                'count': int(churn_risk[risk]),
                'percentage': round((churn_risk[risk] / len(customer_data)) * 100, 1),
                'avg_clv': round(risk_data['Advanced_CLV'].mean(), 2)
            }
        
        return jsonify({
            'status': 'success',
            'segmentation_analysis': {
                'clv_segments': clv_analysis,
                'churn_risk': churn_analysis,
                'total_customers': len(customer_data),
                'total_revenue': round(customer_data['Advanced_CLV'].sum(), 2),
                'avg_clv': round(customer_data['Advanced_CLV'].mean(), 2)
            },
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🚀 Starting CLV Analytics API Server...")
    print("=" * 50)
    
    # Load models on startup
    load_models()
    
    print(f"Model Status: {'✅ Loaded' if model_loaded else '❌ Not Loaded'}")
    print(f"Customer Data: {'✅ Available' if customer_data is not None else '❌ Not Available'}")
    print("")
    print("Available Endpoints:")
    print("  📄 GET  /           - API Documentation")
    print("  💓 GET  /health     - Health Check")
    print("  🎯 POST /predict    - Single Customer CLV Prediction")
    print("  📊 POST /predict/batch - Batch Customer Predictions")
    print("  🏆 GET  /customers/top - Top Customers by CLV")
    print("  📈 GET  /segments   - Segmentation Analysis")
    print("")
    print("🌐 Server starting at: http://localhost:5000")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=5000, debug=True)