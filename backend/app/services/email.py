from sqlalchemy.orm import Session

from .. import config
from ..models import Plan, Subscription, User, utcnow


def send_email(to: str, subject: str, body: str, outbox=None):
    """Send email via SMTP. In dev mode (no SMTP_HOST), log + capture to the
    app's dev outbox (tests/e2e hook; never used when SMTP is configured)."""
    if not config.SMTP_HOST:
        if outbox is not None:
            outbox.append({"to": to, "subject": subject, "body": body})
        # Print the full body (incl. the verify/reset link): with no SMTP the
        # server console is the only place a local user can reach the link,
        # and publish/checkout stay blocked until the address is verified.
        print(f"[DEV EMAIL] To: {to} | Subject: {subject}\n{body}", flush=True)
        return True
    try:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        if "<p" in body:
            # Letterhead for HTML bodies only (plain-text bodies untouched);
            # alt text keeps the wordmark readable when images are blocked.
            logo_url = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/assets/brand/logo-light.svg"
            body = (f'<p><img src="{logo_url}" alt="OxyCare BD" width="160" '
                    f'style="max-width:160px;height:auto"></p>\n' + body)
        msg = MIMEMultipart()
        msg["From"] = config.SMTP_FROM
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html"))
        
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            if config.SMTP_USER and config.SMTP_PASS:
                server.login(config.SMTP_USER, config.SMTP_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False


def send_expiry_warnings(db: Session):
    """Send plan expiry warnings (7 days and 1 day before). Returns count sent."""
    from datetime import timedelta
    now = utcnow()
    sent = 0
    
    for days_before in [7, 1]:
        target_date = now + timedelta(days=days_before)
        subs = db.query(Subscription).filter(
            Subscription.status == "active",
            Subscription.current_period_end >= target_date,
            Subscription.current_period_end < target_date + timedelta(days=1)
        ).all()
        
        for sub in subs:
            user = db.get(User, sub.user_id)
            plan = db.get(Plan, sub.plan_id)
            if user and plan:
                # Banglish email voice (default bn-mix; plain English is not
                # auto-selected after the Banglish correction).
                subject = f"আপনার {plan.name} Plan {days_before} দিনের মধ্যে শেষ হবে"
                body = f"""
                <p>স্বাগতম, {user.name}!</p>
                <p>আপনার <strong>{plan.name}</strong> Plan শেষ হবে <strong>{sub.current_period_end.strftime('%Y-%m-%d')}</strong> তারিখে।</p>
                <p>{plan.max_sites}টি Site আর {plan.storage_mb} MB Storage চালিয়ে যেতে অনুগ্রহ করে Renew করুন।</p>
                <p><a href="{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app">Renew করতে Login করুন</a></p>
                """
                if send_email(user.email, subject, body):
                    sent += 1
    return sent
