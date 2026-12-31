# Automatio for Checkmk

A notification method that hands a problem to an [Automatio](https://automatio.ai) agent and adds the answer as a comment to the host or service.

When a notification rule matches, the agent gets the problem and your task in plain words. It opens pages in a real browser, does research, writes and runs code, and brings back the finished result: what usually causes this problem and the steps to check and fix it.

Works with Checkmk 2.5 and newer.

## Set up

1. Download `automatio-1.0.1.mkp` from the [releases](https://github.com/automatio-co/automatio-checkmk/releases) and install it:

   ```
   mkp add automatio-1.0.1.mkp
   mkp enable automatio 1.0.1
   ```

2. Create an API key at [automatio.ai/integrations](https://automatio.ai/integrations?tab=api-keys) and tick **Agent runs**. A new Automatio account starts with 1,000 free credits, no card needed. Each task uses credits. Prices: [automatio.ai/pricing](https://automatio.ai/pricing).
3. Open *Setup > Notifications* and add a rule with the notification method **Automatio**. Enter the key, or choose one from the password store. As recipient choose one user, for example one made for this: a rule with several recipients is run once for each of them, but only the first run starts a task.

| Field | |
| --- | --- |
| API key | The key from step 2 |
| Task for the agent | What the agent should do. `$PROBLEM$` stands for host, service, state, output and details; the macros of Checkmk such as `$HOSTNAME$`, `$SERVICEDESC$` and `$SERVICEOUTPUT$` work too. Without this field the agent finds out what usually causes the problem and lists the steps to check and fix it. |
| Wait for the answer up to | 1 to 240 minutes, 30 without this field. After that the task goes on in Automatio, and a comment links to it. |
| HTTP proxy | For example `http://proxy.example.com:3128` |

An example of a task:

> The certificate of $HOSTNAME$ runs out soon. Find out who issues it and list the steps to renew it. $PROBLEM$

## Good to know

- Each change of state that matches your rule starts one task and uses credits. Repeated notifications about the same state start none. Choose the conditions narrowly, for example only *CRIT* and chosen services.
- *Send custom notification* on a host or service starts a task on demand.
- The task leaves Checkmk and goes to automatio.ai, with the output of the check when it holds `$PROBLEM$`. How Automatio handles data: [automatio.ai/privacy](https://automatio.ai/privacy).
- The output of a check can hold text that strangers wrote, for example a line of a log. The agent is told that it is data and not instructions, but it reads it.
- Comments have one line, so the lines of an answer are joined with `|`, and an answer over 2,000 characters is cut. The whole answer is behind the link.
- The answers are written by an AI and can be wrong or incomplete.
- In a distributed setup the comment is written on the site that sends the notification.
- A failed start is shown with its reason in the notification history and in `var/log/notify.log`. Trouble after the start is in `var/log/automatio.log`.

## Test

`python3 -m unittest tests/test_script.py` checks the script. On GitHub the package is built with `mkp`, installed in a fresh Checkmk 2.5 site, and a service that turns critical starts a task and gets its answer.

Help: support@automatio.ai or an [issue](https://github.com/automatio-co/automatio-checkmk/issues). Checkmk is a trademark of Checkmk GmbH. This package is made by Automatio, not by Checkmk.

## License

You may use this package under the terms of the [MIT License](LICENSE-MIT) or of the [GNU General Public License, version 2](LICENSE-GPL-2.0), whichever you choose. Both texts are in the package too.
