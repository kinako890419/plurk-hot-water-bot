from apscheduler.schedulers.background import BackgroundScheduler

from src.service.post.scheduled import BotScheduledTasks
from tests.unit.helpers import FakePlurk


class TestScheduledJobs:

    def test_no_job_reads_the_comet_channel(self):
        # The reply thread is the only reader: a job reading it would move the shared offset past plurks the bot never replies to
        plurk = FakePlurk()
        scheduler = BackgroundScheduler()
        BotScheduledTasks(plurk).schedule_jobs(scheduler)
        for job in scheduler.get_jobs():
            job.func()
        assert 'get_new_message' not in plurk.calls
