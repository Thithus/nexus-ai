# Scheduled reports

Open Proactive → Advanced automation on the Windows dashboard. Morning check loads a daily 08:00 template. Choose Preview only to read current measurements without creating a schedule, run or task. Adjust the time and select Enable schedule. Check the confirmation carefully. Run now uses the saved settings immediately. Open Run history to inspect the outcome.

| Condition at run time | Smart selection |
| --- | --- |
| Always | Open and overdue task counts, PC status, battery |
| At least one overdue task | Open and overdue task counts |
| Below 10 GiB free on the system drive | CPU, memory and free storage |
| RAM at least 90% used | PC status and battery |

Choosing individual checks overrides Smart selection. Network reports the number of active non-loopback interfaces. These checks use fixed rules and local data. They do not test internet connectivity. No model or cloud account is involved.

## Scheduling

Choose daily, weekdays, weekends or a weekday for a weekly run. The scheduler uses the laptop clock, checks about every 30 seconds and remains active when the browser closes. Keep the laptop awake and START.cmd running. It does not install a service, wake the laptop or run while Windows is off.

Each scheduled occurrence has a 10-minute window, including after startup or resume. Saving near a scheduled time can cause an immediate run. A missed window is skipped without an entry. A condition is checked once per occurrence. A false condition records Skipped. A failed reading records Failed. Neither creates a follow-up. Run now is separate and does not consume the scheduled occurrence. Pause prevents new automatic and manual runs. Resume can catch the remaining part of the current window.

## Follow-ups and Windows

Leave the optional task blank for reports only. A successful run can add one undated task unless a matching open title already exists. Matching uses SQLite NOCASE. Completed tasks can recur. For due dates use the existing Automatic tasks panel.

To link a workflow, first save it in Windows control. Refresh runs and choose it in the schedule form. After a completed run choose Review workflow to open the existing preview and approval prompt. Cancel to leave Windows unchanged. Scheduled jobs cannot launch programs or call an AI. Deleting the saved workflow removes the ability to review it from this schedule.

## Maintenance

Up to 20 automations can be stored. The latest 100 results across all jobs are retained in SQLite. Choose Refresh runs for immediate updates. Delete removes the schedule and its run history. Created tasks and audit events remain. To change a schedule, pause the old copy and create a revised one. Settings for reminders and quiet hours are independent. The Pocket interface does not manage schedules. Follow-up tasks are ordinary tasks and may be visible on a paired phone.
