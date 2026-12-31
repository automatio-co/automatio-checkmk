# Copyright (c) 2026 Automatio. SPDX-License-Identifier: MIT OR GPL-2.0-only
"""The form for the notification method Automatio."""
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, Integer, MultilineText, Password, String, validators
from cmk.rulesets.v1.rule_specs import NotificationParameters, Topic


def _form() -> Dictionary:
    return Dictionary(
        elements={
            "api_key": DictElement(
                required=True,
                parameter_form=Password(
                    title=Title("API key"),
                    help_text=Help('Create it at https://automatio.ai/integrations?tab=api-keys and tick "Agent runs". Each task uses credits of your Automatio account.'),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
            ),
            "task": DictElement(
                parameter_form=MultilineText(
                    title=Title("Task for the agent"),
                    help_text=Help(
                        "What the agent should do, in plain words. $PROBLEM$ stands for host, service, state, output and details. "
                        "The macros of Checkmk such as $HOSTNAME$, $SERVICEDESC$ and $SERVICEOUTPUT$ work too. "
                        "Without this field the agent finds out what usually causes the problem and lists the steps to check and fix it. "
                        "The text goes to automatio.ai."
                    ),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
            ),
            "wait_minutes": DictElement(
                parameter_form=Integer(
                    title=Title("Wait for the answer up to"),
                    help_text=Help("After that the task goes on in Automatio, and a comment links to it."),
                    unit_symbol="min",
                    prefill=DefaultValue(30),
                    custom_validate=(validators.NumberInRange(1, 240),),
                ),
            ),
            "proxy": DictElement(
                parameter_form=String(
                    title=Title("HTTP proxy"),
                    help_text=Help("For example http://proxy.example.com:3128. Without this field the environment of the site decides."),
                ),
            ),
        },
    )


rule_spec_automatio = NotificationParameters(
    title=Title("Automatio"),
    topic=Topic.NOTIFICATIONS,
    parameter_form=_form,
    name="automatio",
)
