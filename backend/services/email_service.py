import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

_PLACEHOLDERS = {"TU_CORREO_GMAIL_AQUI", "TU_APP_PASSWORD_AQUI", "", None}


class EmailService:

    def __init__(self):
        self.sender = os.getenv("GMAIL_SENDER", "")
        self.app_password = os.getenv("GMAIL_APP_PASSWORD", "")

    def _is_configured(self) -> bool:
        if self.sender in _PLACEHOLDERS or self.app_password in _PLACEHOLDERS:
            return False
        return True

    def send_order_confirmation(
        self,
        destinatario_correo: str,
        destinatario_nombre: str,
        id_preorden: int,
        productos: list[dict],
        monto_total: float,
        fecha: str,
    ) -> bool:
        if not self._is_configured():
            logger.warning(
                "EmailService: GMAIL_SENDER o GMAIL_APP_PASSWORD no configurados. "
                "Correo de confirmación no enviado."
            )
            return False

        try:
            filas_productos = ""
            for p in productos:
                nombre = p.get("nombre_producto", p.get("nombre", "Producto"))
                cantidad = p.get("cantidad_pedida", p.get("cantidad", 1))
                precio = p.get("precio_historico", p.get("precio_unitario", 0))
                subtotal = float(precio) * int(cantidad)
                filas_productos += f"""
                <tr>
                    <td style="padding:10px;border-bottom:1px solid #e5e7eb;">{nombre}</td>
                    <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">{cantidad}</td>
                    <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;">Bs. {float(precio):,.2f}</td>
                    <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;">Bs. {subtotal:,.2f}</td>
                </tr>
                """

            html_body = f"""
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Confirmación de Pedido</title>
</head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f3f4f6;padding:40px 0;">
    <tr>
      <td align="center">
        <table width="600" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 6px rgba(0,0,0,0.07);">
          <!-- Header -->
          <tr>
            <td style="background:#1a1a1a;padding:30px 40px;text-align:center;">
              <h1 style="color:#ffffff;margin:0;font-size:24px;letter-spacing:-0.5px;">
                ⚡ NexTech Store
              </h1>
              <p style="color:#9ca3af;margin:6px 0 0;font-size:14px;">Tu tienda de tecnología en Bolivia</p>
            </td>
          </tr>
          <!-- Success Banner -->
          <tr>
            <td style="background:#2563EB;padding:20px 40px;text-align:center;">
              <h2 style="color:#ffffff;margin:0;font-size:20px;">
                ✅ Pedido Confirmado
              </h2>
              <p style="color:#bfdbfe;margin:8px 0 0;font-size:14px;">
                Pedido <strong>#{id_preorden}</strong> — {fecha}
              </p>
            </td>
          </tr>
          <!-- Greeting -->
          <tr>
            <td style="padding:30px 40px 10px;">
              <p style="font-size:16px;color:#1a1a1a;margin:0;">
                Hola <strong>{destinatario_nombre}</strong>,
              </p>
              <p style="font-size:14px;color:#6b7280;margin:10px 0 0;">
                Tu pedido ha sido registrado exitosamente. A continuación el detalle:
              </p>
            </td>
          </tr>
          <!-- Products Table -->
          <tr>
            <td style="padding:10px 40px 20px;">
              <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
                <thead>
                  <tr style="background:#f9fafb;">
                    <th style="padding:12px 10px;text-align:left;font-size:13px;color:#374151;border-bottom:2px solid #e5e7eb;">Producto</th>
                    <th style="padding:12px 10px;text-align:center;font-size:13px;color:#374151;border-bottom:2px solid #e5e7eb;">Cant.</th>
                    <th style="padding:12px 10px;text-align:right;font-size:13px;color:#374151;border-bottom:2px solid #e5e7eb;">P. Unit.</th>
                    <th style="padding:12px 10px;text-align:right;font-size:13px;color:#374151;border-bottom:2px solid #e5e7eb;">Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  {filas_productos}
                </tbody>
                <tfoot>
                  <tr style="background:#f9fafb;">
                    <td colspan="3" style="padding:14px 10px;text-align:right;font-weight:bold;font-size:15px;color:#1a1a1a;">
                      TOTAL
                    </td>
                    <td style="padding:14px 10px;text-align:right;font-weight:bold;font-size:16px;color:#2563EB;">
                      Bs. {monto_total:,.2f}
                    </td>
                  </tr>
                </tfoot>
              </table>
            </td>
          </tr>
          <!-- Info Box -->
          <tr>
            <td style="padding:0 40px 30px;">
              <div style="background:#eff6ff;border-left:4px solid #2563EB;border-radius:6px;padding:16px 20px;">
                <p style="margin:0;font-size:13px;color:#1e40af;font-weight:bold;">Próximos pasos</p>
                <p style="margin:6px 0 0;font-size:13px;color:#3b82f6;">
                  Un asesor de NexTech Store se contactará contigo para coordinar el método de pago y la entrega.
                </p>
              </div>
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td style="background:#1a1a1a;padding:20px 40px;text-align:center;">
              <p style="color:#9ca3af;margin:0;font-size:12px;">
                NexTech Store — Tu tienda de tecnología en Bolivia
              </p>
              <p style="color:#6b7280;margin:6px 0 0;font-size:11px;">
                Este correo fue generado automáticamente. Por favor no respondas a este mensaje.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""

            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"✅ Confirmación de Pedido #{id_preorden} — NexTech Store"
            msg["From"] = f"NexTech Store <{self.sender}>"
            msg["To"] = destinatario_correo

            msg.attach(MIMEText(html_body, "html", "utf-8"))

            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(self.sender, self.app_password)
                server.sendmail(self.sender, destinatario_correo, msg.as_string())

            logger.info(f"Correo de confirmación enviado a {destinatario_correo} para pedido #{id_preorden}")
            return True

        except Exception as e:
            logger.error(f"Error enviando correo de confirmación: {e}")
            return False

    def send_qr_email(
        self,
        destinatario_correo: str,
        destinatario_nombre: str,
        id_preorden: int,
        monto_total: float,
        qr_img_url: str,
    ) -> bool:
        if not self._is_configured():
            logger.warning("EmailService: credenciales no configuradas. QR no enviado por correo.")
            return False
        try:
            html_body = f"""
<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"><title>QR de Pago</title></head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f3f4f6;padding:40px 0;">
    <tr><td align="center">
      <table width="520" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 6px rgba(0,0,0,0.07);">
        <tr><td style="background:#1a1a1a;padding:28px 40px;text-align:center;">
          <h1 style="color:#fff;margin:0;font-size:22px;">⚡ NexTech Store</h1>
          <p style="color:#9ca3af;margin:6px 0 0;font-size:13px;">Tu tienda de tecnología en Bolivia</p>
        </td></tr>
        <tr><td style="background:#2563EB;padding:18px 40px;text-align:center;">
          <h2 style="color:#fff;margin:0;font-size:18px;">📱 QR de Pago — Pedido #{id_preorden}</h2>
          <p style="color:#bfdbfe;margin:6px 0 0;font-size:13px;">Total: <strong>Bs. {monto_total:,.2f}</strong></p>
        </td></tr>
        <tr><td style="padding:30px 40px;text-align:center;">
          <p style="font-size:15px;color:#1a1a1a;margin:0 0 20px;">Hola <strong>{destinatario_nombre}</strong>,</p>
          <p style="font-size:14px;color:#6b7280;margin:0 0 24px;">Escanea este código QR para ver los detalles de tu pedido:</p>
          <img src="{qr_img_url}" width="240" height="240" alt="QR Pedido #{id_preorden}"
               style="border:3px solid #e5e7eb;border-radius:12px;display:block;margin:0 auto 20px;">
          <p style="font-size:12px;color:#9ca3af;margin:0;">
            Escanea el código QR con tu teléfono para ver los datos completos de tu pedido.
          </p>
        </td></tr>
        <tr><td style="background:#1a1a1a;padding:18px 40px;text-align:center;">
          <p style="color:#9ca3af;margin:0;font-size:12px;">NexTech Store — Tu tienda de tecnología en Bolivia</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"📱 QR de Pago — Pedido #{id_preorden} — NexTech Store"
            msg["From"] = f"NexTech Store <{self.sender}>"
            msg["To"] = destinatario_correo
            msg.attach(MIMEText(html_body, "html", "utf-8"))
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(self.sender, self.app_password)
                server.sendmail(self.sender, destinatario_correo, msg.as_string())
            logger.info(f"QR enviado a {destinatario_correo} para pedido #{id_preorden}")
            return True
        except Exception as e:
            logger.error(f"Error enviando QR por correo: {e}")
            return False
