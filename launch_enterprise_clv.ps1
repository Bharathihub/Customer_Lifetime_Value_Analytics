#!/usr/bin/env powershell
# Launch Enterprise CLV Analytics Platform

Write-Host "🏢 LAUNCHING ENTERPRISE CLV ANALYTICS PLATFORM" -ForegroundColor Green
Write-Host "=" * 50 -ForegroundColor Blue

# Check if Python is available
$pythonVersion = python --version 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Python found: $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "❌ Python not found. Please install Python." -ForegroundColor Red
    exit 1
}

# Check virtual environment
if (Test-Path "clv_env") {
    Write-Host "✅ Virtual environment found" -ForegroundColor Green
    & .\clv_env\Scripts\Activate.ps1
} else {
    Write-Host "⚠️  No virtual environment found, using system Python" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "🚀 Starting Services..." -ForegroundColor Cyan
Write-Host ""

# Start CLV API Service
Write-Host "📡 Starting CLV API Service (Port 5000)..." -ForegroundColor Yellow
Start-Job -ScriptBlock { python clv_api.py } -Name "CLV_API" | Out-Null

# Wait for API to start
Start-Sleep -Seconds 3

# Start Simple Dashboard  
Write-Host "📊 Starting Simple Dashboard (Port 8504)..." -ForegroundColor Yellow
Start-Job -ScriptBlock { streamlit run simple_dashboard.py --server.headless true --server.port 8504 } -Name "Simple_Dashboard" | Out-Null

# Start Enterprise Dashboard
Write-Host "🏢 Starting Enterprise Dashboard (Port 8505)..." -ForegroundColor Yellow
Start-Job -ScriptBlock { streamlit run enterprise_dashboard.py --server.headless true --server.port 8505 } -Name "Enterprise_Dashboard" | Out-Null

# Wait for services to start
Write-Host "⏳ Waiting for services to initialize..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "✅ ENTERPRISE CLV SYSTEM IS NOW RUNNING!" -ForegroundColor Green
Write-Host "=" * 50 -ForegroundColor Blue
Write-Host ""
Write-Host "📡 Available Services:" -ForegroundColor White
Write-Host "   🔗 CLV API:              http://localhost:5000" -ForegroundColor Cyan
Write-Host "   📊 Simple Dashboard:      http://localhost:8504" -ForegroundColor Cyan  
Write-Host "   🏢 Enterprise Dashboard:  http://localhost:8505" -ForegroundColor Cyan
Write-Host ""
Write-Host "🎯 ENTERPRISE FEATURES:" -ForegroundColor Green
Write-Host "   ✅ Multi-dataset file upload (CSV/Excel)" -ForegroundColor White
Write-Host "   ✅ Dynamic column mapping interface" -ForegroundColor White
Write-Host "   ✅ Real-time CLV analysis & insights" -ForegroundColor White
Write-Host "   ✅ Advanced statistical modeling" -ForegroundColor White
Write-Host "   ✅ Customer segmentation & churn analysis" -ForegroundColor White
Write-Host "   ✅ Business intelligence reporting" -ForegroundColor White
Write-Host "   ✅ Data export & download capabilities" -ForegroundColor White
Write-Host ""

# Open browsers
Write-Host "🌐 Opening Enterprise Dashboard in browser..." -ForegroundColor Cyan
Start-Process "http://localhost:8505"

Write-Host ""
Write-Host "ℹ️  USAGE INSTRUCTIONS:" -ForegroundColor Yellow
Write-Host "   1. Upload your customer transaction data (CSV/Excel)" -ForegroundColor White
Write-Host "   2. Map your columns (Date, CustomerID, Amount)" -ForegroundColor White
Write-Host "   3. Click 'Analyze Customer Data' to get insights" -ForegroundColor White
Write-Host "   4. Explore segmentation, CLV analysis & recommendations" -ForegroundColor White
Write-Host "   5. Export results for business reporting" -ForegroundColor White
Write-Host ""
Write-Host "💡 TIP: The Enterprise Dashboard supports any transaction dataset!" -ForegroundColor Green
Write-Host ""
Write-Host "Press Ctrl+C to stop all services when done." -ForegroundColor Red
Write-Host ""

# Keep script running
try {
    while ($true) {
        Start-Sleep -Seconds 10
        
        # Check if jobs are still running
        $jobs = Get-Job
        $runningJobs = $jobs | Where-Object { $_.State -eq "Running" }
        
        if ($runningJobs.Count -eq 0) {
            Write-Host "⚠️  All services stopped. Exiting..." -ForegroundColor Yellow
            break
        }
    }
} finally {
    # Cleanup
    Write-Host ""
    Write-Host "🛑 Stopping all services..." -ForegroundColor Red
    Get-Job | Stop-Job
    Get-Job | Remove-Job -Force
    Write-Host "✅ All services stopped." -ForegroundColor Green
}