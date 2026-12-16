import json
import logging
import re
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


_time_out = 80
_jsonp_re = re.compile(r'CometChannel\.scriptCallback\((.+)\);\s*')

logger = logging.getLogger(__name__)

class PlurkUtils:
    def __init__(self, plurk_api):
        self.plurk = plurk_api
        self.new_offset = -1
        # Time of the newest mention alert handled. Starts now, so mentions from before startup get no reply.
        self.mention_cursor = datetime.now(timezone.utc)

    def add_all_as_friends(self):
        try:
            # Pending friend requests, read first only to log who gets added
            alerts = self.plurk.callAPI('/APP/Alerts/getActive') or []
            new_friends = [a.get('from_user') or {} for a in alerts if a.get('type') == 'friendship_request']

            self.plurk.callAPI('/APP/Alerts/addAllAsFriends')

            if new_friends:
                logger.info("Added friends", extra={'event': 'add_friends', 'friends': [
                    {'id': u.get('id'), 'nick_name': u.get('nick_name'), 'display_name': u.get('display_name')}
                    for u in new_friends
                ]})
        except Exception as e:
            logger.error(f"Cannot add all as friends: {e}")

    def get_new_message(self):
        """Long-poll the comet channel for new messages.

        Returns the new messages (or None). Raises on failure, so callers can tell
        "nothing new" from "Plurk unreachable" and back off.
        """
        comet_channel = self._get_comet_channel()
        req = urllib.request.urlopen(comet_channel % self.new_offset, timeout=_time_out)
        rawdata = req.read().decode('utf-8')
        match = _jsonp_re.match(rawdata)
        if match:
            rawdata = match.group(1)
        data = json.loads(rawdata)
        self.new_offset = data.get('new_offset', -1)

        return data.get('data')

    def get_current_user_id(self):
        try:
            user_info = self.plurk.callAPI('/APP/Users/me')
            return user_info.get('id')
        except Exception as e:
            logger.error(f"Cannot get current user ID: {e}")

    def is_friend(self, user_id):
        try:
            # logger.info(f"Check if user '{user_id}' is in friend list...")

            current_user_id = self.get_current_user_id()
            if not current_user_id:
                return False

            friends_data = []
            offset = 0

            while True:
                batch = self.plurk.callAPI('/APP/FriendsFans/getFriendsByOffset', {
                    'user_id': current_user_id,
                    'offset': offset,
                    'limit': 100
                })

                if not batch or len(batch) == 0:
                    break

                friends_data.extend(batch)
                offset += 100

                if len(batch) < 100: # last page
                    break

            friend_ids = {friend['id'] for friend in friends_data}

            return user_id in friend_ids

        except Exception as e:
            logger.error(f"Error occurred while checking friend list: {e}")
            return False

    def respond_post(self, pid, content, qualifier):
        """Post a response to a plurk.

        Raises:
            RuntimeError: Plurk rejected the response (e.g. too long); the message has plurk.error().
            Exception: whatever plurk-oauth raises on a network failure.
        """
        result = self.plurk.callAPI('/APP/Responses/responseAdd', {
            'plurk_id': pid,
            'content': content,
            'qualifier': qualifier
        })
        if result is None: # plurk-oauth returns None on an HTTP error instead of raising
            raise RuntimeError(f"responseAdd failed: {self.plurk.error()}")

    def post_new_plurk(self, content, qualifier='says'):
        try:
            params = {
                'content': content,
                'qualifier': qualifier
            }

            self.plurk.callAPI('/APP/Timeline/plurkAdd', params)
            # logger.info(f"Posted new plurk: {content}")

        except Exception as e:
            logger.error(f"Error occurred while posting a new plurk: {e}")

    def like_plurk(self, plurk_id_list: list[int]):
        if not plurk_id_list:
            return
        try:
            params = {'ids': json.dumps(plurk_id_list)}
            self.plurk.callAPI('/APP/Timeline/favoritePlurks', params)
            logger.info("Liked plurks", extra={'event': 'like', 'plurk_ids': plurk_id_list})

        except Exception as e:
            logger.error(f"Error occurred while liking plurk. {e}")

    def get_new_mentions(self):
        """Mention alerts newer than mention_cursor, oldest first, and move the cursor past them.

        A plurk that mentions the bot never comes as new_plurk on the comet channel, Plurk sends an
        update_notification and adds a "mentioned" alert. Only mentions in the plurk itself count
        (response_id is null), a mention in a response is ignored.

        Raises:
            RuntimeError: Plurk rejected the call; the message has plurk.error().
        """
        # A new alert is in getActive first and moves to getHistory later, so read both
        alerts = []
        for path in ('/APP/Alerts/getActive', '/APP/Alerts/getHistory'):
            result = self.plurk.callAPI(path)
            if result is None:  # plurk-oauth returns None on an HTTP error instead of raising
                raise RuntimeError(f"{path} failed: {self.plurk.error()}")
            alerts.extend(result)

        new = {}  # plurk_id -> (posted, alert); the same alert can be in both lists
        for alert in alerts:
            if alert.get('type') != 'mentioned' or alert.get('response_id') or not alert.get('plurk_id'):
                continue
            posted = parsedate_to_datetime(alert['posted'])
            if posted > self.mention_cursor:
                new[alert['plurk_id']] = (posted, alert)
        new = list(new.values())
        new.sort(key=lambda item: item[0])
        if new:
            self.mention_cursor = new[-1][0]
        return [alert for _, alert in new]

    def get_plurk(self, plurk_id):
        """The plurk's data, None when it is gone (deleted) or the call fails."""
        result = self.plurk.callAPI('/APP/Timeline/getPlurk', {'plurk_id': plurk_id})
        if result is None:
            logger.warning("getPlurk failed", extra={'plurk_id': plurk_id, 'error': str(self.plurk.error())})
            return None
        return result.get('plurk')

    def _get_comet_channel(self):
        comet = self.plurk.callAPI('/APP/Realtime/getUserChannel')
        if not comet:  # plurk-oauth returns None on an HTTP error instead of raising
            raise RuntimeError(f"getUserChannel failed: {self.plurk.error()}")
        comet_channel = comet.get('comet_server') + "&new_offset=%d"

        return comet_channel
