#!/usr/bin/env python3
"""
Test the comprehensive analysis pipeline
"""
import requests
import json
import time

API_BASE = 'http://localhost:5001/api'

def test_comprehensive_analysis():
    """Test the comprehensive analysis endpoint"""
    project_id = 4  # Fort Mac Test
    route_id = 4    # Route Fort Mac 1
    
    print("🧪 Testing Comprehensive Analysis Pipeline")
    print("=" * 50)
    
    try:
        # Test the comprehensive analysis endpoint
        print(f"📡 Calling comprehensive analysis for project {project_id}, route {route_id}...")
        
        start_time = time.time()
        response = requests.post(
            f'{API_BASE}/projects/{project_id}/routes/{route_id}/run-comprehensive-analysis',
            json={'kp_interval_meters': 10.0},
            timeout=300  # 5 minute timeout
        )
        end_time = time.time()
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Comprehensive Analysis SUCCESS!")
            print(f"   Processing Time: {end_time - start_time:.1f} seconds")
            print(f"   KP Points: {result['kp_points_created']:,}")
            print(f"   Sample Areas: {result['sample_areas_created']:,}")
            print(f"   Vector Points: {result['vector_analysis_points']:,}")
            print(f"   Total Area: {result['total_area_hectares']:.2f} hectares")
            if result['avg_azimuth_degrees']:
                print(f"   Average Azimuth: {result['avg_azimuth_degrees']:.1f}°")
            if result['max_deflection_degrees']:
                print(f"   Max Deflection: {result['max_deflection_degrees']:.1f}°")
            print(f"   Summary: {result['summary']}")
            return True
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Test Error: {e}")
        return False

def test_database_functions():
    """Test the database functions directly via API"""
    route_id = 4
    
    print("\n🧪 Testing Database Functions")
    print("=" * 50)
    
    try:
        response = requests.get(f'{API_BASE}/test/analysis-pipeline/{route_id}')
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Database Tests Complete!")
            print(f"   Total Tests: {result['total_tests']}")
            print(f"   Passed: {result['passed_tests']}")
            print(f"   Failed: {result['failed_tests']}")
            
            print("\n📋 Test Results:")
            for test in result['test_results']:
                status = "✅" if test['success'] else "❌"
                print(f"   {status} {test['test_name']}: {test['result_summary']}")
                print(f"      Execution Time: {test['execution_time_seconds']:.2f}s")
            
            return result['failed_tests'] == 0
        else:
            print(f"❌ API Error: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Test Error: {e}")
        return False

def check_api_health():
    """Check if API is running"""
    try:
        response = requests.get(f'{API_BASE}/health')
        if response.status_code == 200:
            print("✅ API Health Check: OK")
            return True
        else:
            print(f"❌ API Health Check Failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API Connection Failed: {e}")
        return False

def main():
    print("🚀 Pipeline Analysis Testing Framework")
    print("=" * 60)
    
    # Check API health first
    if not check_api_health():
        print("❌ Cannot proceed - API server not responding")
        return
    
    # Test database functions
    db_tests_passed = test_database_functions()
    
    # Test comprehensive analysis
    analysis_passed = test_comprehensive_analysis()
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TESTING SUMMARY")
    print("=" * 60)
    print(f"Database Functions: {'✅ PASSED' if db_tests_passed else '❌ FAILED'}")
    print(f"Comprehensive Analysis: {'✅ PASSED' if analysis_passed else '❌ FAILED'}")
    
    if db_tests_passed and analysis_passed:
        print("\n🎉 ALL TESTS PASSED! System ready for production.")
    else:
        print("\n⚠️  Some tests failed. Check logs above for details.")

if __name__ == '__main__':
    main()
