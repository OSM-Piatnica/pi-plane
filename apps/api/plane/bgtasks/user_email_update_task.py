# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Python imports
import logging

# Third party imports
from celery import shared_task

# Django imports
from django.core.mail import EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string

# Module imports
from plane.authentication.utils.email_change import is_current_address_code_live
from plane.license.utils.instance_value import get_email_configuration
from django.utils.html import format_html

from plane.db.models import User
from plane.utils.email import generate_plain_text_from_html
from plane.utils.email_i18n import DEFAULT_LANGUAGE, translate, user_language
from plane.utils.exception_logger import log_exception


def _language_of(user_id):
    """The language of the person's profile; English when the task was not told who it is for."""
    user = User.objects.filter(pk=user_id).first() if user_id else None
    return user_language(user) if user else DEFAULT_LANGUAGE


@shared_task
def send_email_update_one_time_code(email, token, user_id=None, new_email=None):
    """
    Send a code that confirms an email change.

    Args:
        email: The address the code is sent to
        token: The code
        user_id: The account, for the language of the mail
        new_email: The address the account would move to; only given when the code goes to the current address
    """
    try:
        # This mail names the new address, so it is dropped if the request was superseded while queued
        if new_email and not is_current_address_code_live(email, new_email, token):
            return

        (
            EMAIL_HOST,
            EMAIL_HOST_USER,
            EMAIL_HOST_PASSWORD,
            EMAIL_PORT,
            EMAIL_USE_TLS,
            EMAIL_USE_SSL,
            EMAIL_FROM,
        ) = get_email_configuration()

        # Send the mail
        language = _language_of(user_id)
        subject = translate(language, "email_change_confirm.subject" if new_email else "email_update_code.subject")
        context = {"code": token, "email": email, "new_email": new_email, "email_language": language}

        html_content = render_to_string("emails/auth/one_time_code_signin.html", context)
        text_content = generate_plain_text_from_html(html_content)

        connection = get_connection(
            host=EMAIL_HOST,
            port=int(EMAIL_PORT),
            username=EMAIL_HOST_USER,
            password=EMAIL_HOST_PASSWORD,
            use_tls=EMAIL_USE_TLS == "1",
            use_ssl=EMAIL_USE_SSL == "1",
        )

        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=EMAIL_FROM,
            to=[email],
            connection=connection,
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        logging.getLogger("plane.worker").info("Email sent successfully.")
        return
    except Exception as e:
        log_exception(e)
        return


@shared_task
def send_email_update_confirmation(email, user_id=None):
    """
    Send a confirmation email to the user after their email address has been successfully updated.

    Args:
        email: The new email address that was successfully updated
    """
    try:
        (
            EMAIL_HOST,
            EMAIL_HOST_USER,
            EMAIL_HOST_PASSWORD,
            EMAIL_PORT,
            EMAIL_USE_TLS,
            EMAIL_USE_SSL,
            EMAIL_FROM,
        ) = get_email_configuration()

        # Send the confirmation email
        language = _language_of(user_id)
        subject = translate(language, "email_updated.subject")
        context = {
            "email": email,
            "email_strong": format_html("<strong>{}</strong>", email),
            "email_language": language,
        }

        html_content = render_to_string("emails/user/email_updated.html", context)
        text_content = generate_plain_text_from_html(html_content)

        connection = get_connection(
            host=EMAIL_HOST,
            port=int(EMAIL_PORT),
            username=EMAIL_HOST_USER,
            password=EMAIL_HOST_PASSWORD,
            use_tls=EMAIL_USE_TLS == "1",
            use_ssl=EMAIL_USE_SSL == "1",
        )

        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=EMAIL_FROM,
            to=[email],
            connection=connection,
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        logging.getLogger("plane.worker").info(f"Email update confirmation sent successfully to {email}.")
        return
    except Exception as e:
        log_exception(e)
        return
