"""
Notification System for AgriSense AI
Handles email alerts, SMS notifications, and in-app alerts for critical farm conditions
"""

import os
import json
import sqlite3
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import smtplib

try:
    import mysql.connector
except ImportError:
    mysql = None


class NotificationManager:
    """Manages notifications for farm alerts and recommendations"""
    
    def __init__(self):
        self.email_config = {
            "smtp_server": os.getenv("SMTP_SERVER", "smtp.gmail.com"),
            "smtp_port": int(os.getenv("SMTP_PORT", 587)),
            "sender_email": os.getenv("NOTIFICATION_EMAIL", "agrisense@example.com"),
            "sender_password": os.getenv("NOTIFICATION_PASSWORD", ""),
        }
        self.alerts_thresholds = self._load_alert_thresholds()
    
    def _load_alert_thresholds(self):
        """Load alert thresholds from config or database"""
        thresholds = {
            "temperature": {"critical_high": 42, "warning_high": 38, "critical_low": 5},
            "humidity": {"critical_low": 15, "warning_low": 25, "critical_high": 90},
            "rainfall": {"heavy_risk": 80, "no_rain_risk": 5},
            "moisture": {"critical_low": 20, "warning_low": 35},
            "wind_speed": {"critical": 10, "warning": 7}
        }
        return thresholds
    
    def check_critical_conditions(self, weather_data, farm_data):
        """
        Check if current conditions trigger any alerts
        Returns: List of alert objects
        """
        alerts = []
        
        temp = weather_data.get("temperature", 0)
        humidity = weather_data.get("humidity", 50)
        rainfall = weather_data.get("rainfall", 0)
        moisture = farm_data.get("moisture_level", "Medium")
        wind_speed = weather_data.get("wind_speed", 0)
        
        # Temperature alerts
        if temp >= self.alerts_thresholds["temperature"]["critical_high"]:
            alerts.append(self._create_alert(
                "CRITICAL",
                "Extreme Heat Warning",
                f"Temperature reached {temp}°C. Critical heat stress risk for crops.",
                "temperature"
            ))
        elif temp >= self.alerts_thresholds["temperature"]["warning_high"]:
            alerts.append(self._create_alert(
                "WARNING",
                "High Temperature Alert",
                f"Temperature {temp}°C. Increase irrigation and monitoring.",
                "temperature"
            ))
        
        # Humidity alerts
        if humidity <= self.alerts_thresholds["humidity"]["critical_low"]:
            alerts.append(self._create_alert(
                "CRITICAL",
                "Extreme Dry Conditions",
                f"Humidity at {humidity}%. High evaporation risk.",
                "humidity"
            ))
        elif humidity >= self.alerts_thresholds["humidity"]["critical_high"]:
            alerts.append(self._create_alert(
                "WARNING",
                "High Humidity Alert",
                f"Humidity at {humidity}%. Fungal disease risk increased.",
                "humidity"
            ))
        
        # Rainfall alerts
        if rainfall >= self.alerts_thresholds["rainfall"]["heavy_risk"]:
            alerts.append(self._create_alert(
                "WARNING",
                "Heavy Rainfall Expected",
                f"Rainfall probability {rainfall}%. Prepare for waterlogging.",
                "rainfall"
            ))
        elif rainfall == 0 and temp >= 35:
            alerts.append(self._create_alert(
                "WARNING",
                "No Rain + High Heat",
                "No rainfall expected in hot conditions. Plan irrigation.",
                "rainfall"
            ))
        
        # Soil moisture alerts
        if moisture.lower() in ["low", "very low", "dry"]:
            alerts.append(self._create_alert(
                "WARNING",
                "Low Soil Moisture",
                "Soil moisture is low. Irrigation needed soon.",
                "moisture"
            ))
        
        # Wind speed alerts
        if wind_speed >= self.alerts_thresholds["wind_speed"]["critical"]:
            alerts.append(self._create_alert(
                "WARNING",
                "Strong Wind Alert",
                f"Wind speed {wind_speed} m/s. Risk to delicate crops.",
                "wind"
            ))
        
        return alerts
    
    def _create_alert(self, severity, title, message, alert_type):
        """Create alert object"""
        return {
            "severity": severity,
            "title": title,
            "message": message,
            "type": alert_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    
    def send_email_alert(self, farmer_email, farmer_name, alert_data, farm_context):
        """Send email notification for critical alerts"""
        if not self.email_config["sender_password"]:
            print("[EMAIL] Email not configured. Skipping email notification.")
            return False
        
        try:
            # Create email message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"🚨 AgriSense Alert: {alert_data['title']}"
            msg["From"] = self.email_config["sender_email"]
            msg["To"] = farmer_email
            
            # HTML email template
            html_content = f"""
            <html>
                <head>
                    <style>
                        body {{ font-family: Arial, sans-serif; }}
                        .alert-container {{ background: #f5f5f5; padding: 20px; border-radius: 8px; }}
                        .alert-header {{ color: #d32f2f; font-size: 20px; font-weight: bold; margin-bottom: 10px; }}
                        .alert-body {{ background: white; padding: 15px; border-left: 4px solid #d32f2f; }}
                        .farm-context {{ margin-top: 15px; color: #666; font-size: 12px; }}
                    </style>
                </head>
                <body>
                    <div class="alert-container">
                        <div class="alert-header">⚠️ {alert_data['title']}</div>
                        <div class="alert-body">
                            <p>Hello {farmer_name},</p>
                            <p><strong>{alert_data['message']}</strong></p>
                            <p>Alert Type: {alert_data['type'].upper()}</p>
                            <p>Severity: <strong>{alert_data['severity']}</strong></p>
                            <p>Timestamp: {alert_data['timestamp']}</p>
                            <div class="farm-context">
                                <strong>Your Farm Context:</strong><br>
                                Crop: {farm_context.get('crop_name', 'N/A')}<br>
                                Location: {farm_context.get('location', 'N/A')}<br>
                                Soil Type: {farm_context.get('soil_type', 'N/A')}
                            </div>
                            <p><br><em>Login to AgriSense to view detailed recommendations.</em></p>
                        </div>
                    </div>
                </body>
            </html>
            """
            
            part = MIMEText(html_content, "html")
            msg.attach(part)
            
            # Send email
            with smtplib.SMTP(self.email_config["smtp_server"], self.email_config["smtp_port"]) as server:
                server.starttls()
                server.login(self.email_config["sender_email"], self.email_config["sender_password"])
                server.send_message(msg)
            
            print(f"[EMAIL] Alert sent to {farmer_email}")
            return True
        
        except Exception as e:
            print(f"[EMAIL ERROR] Failed to send email: {str(e)}")
            return False
    
    def save_alert_to_database(self, farmer_id, alert_data, was_notified=False):
        """Save alert to database for historical tracking"""
        try:
            conn = sqlite3.connect('farmer.db')
            cursor = conn.cursor()
            
            # Create table if not exists
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS farmer_alerts (
                    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_id INTEGER,
                    alert_type TEXT,
                    severity TEXT,
                    title TEXT,
                    message TEXT,
                    was_notified BOOLEAN,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    acknowledged BOOLEAN DEFAULT 0
                )
            ''')
            
            cursor.execute('''
                INSERT INTO farmer_alerts 
                (farmer_id, alert_type, severity, title, message, was_notified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                farmer_id,
                alert_data["type"],
                alert_data["severity"],
                alert_data["title"],
                alert_data["message"],
                was_notified,
                alert_data["timestamp"]
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[DB ERROR] Failed to save alert: {str(e)}")
            return False
    
    def get_farmer_alerts(self, farmer_id, limit=10, unacknowledged_only=False):
        """Retrieve alerts for a farmer"""
        try:
            conn = sqlite3.connect('farmer.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM farmer_alerts WHERE farmer_id = ?"
            params = [farmer_id]
            
            if unacknowledged_only:
                query += " AND acknowledged = 0"
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            alerts = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            return alerts
        except Exception as e:
            print(f"[DB ERROR] Failed to retrieve alerts: {str(e)}")
            return []
    
    def acknowledge_alert(self, alert_id):
        """Mark alert as acknowledged by farmer"""
        try:
            conn = sqlite3.connect('farmer.db')
            cursor = conn.cursor()
            
            cursor.execute(
                "UPDATE farmer_alerts SET acknowledged = 1 WHERE alert_id = ?",
                (alert_id,)
            )
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[DB ERROR] Failed to acknowledge alert: {str(e)}")
            return False


# Global notification manager instance
notification_manager = NotificationManager()
