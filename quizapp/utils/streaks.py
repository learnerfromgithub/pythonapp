from datetime import timedelta
from django.utils.timezone import now
from quizapp.models import Result  # Make sure Result model exists
from quizapp.models import StreakFreeze

def calculate_user_streak(user, grace_days=1):
    """
    Streak calculation with grace period and optional freeze tokens.
    """

    results = (
        Result.objects
        .filter(user=user, attempted_at__isnull=False)
        .order_by('-attempted_at')
        .values_list('attempted_at', flat=True)
    )

    if not results:
        return 0

    streak = 0
    today = now().date()
    expected_date = today
    missed_days = 0

    # Get user's freeze tokens
    freeze, _ = StreakFreeze.objects.get_or_create(user=user)

    for dt in results:
        attempt_date = dt.date()

        if attempt_date == expected_date:
            streak += 1
        else:
            days_missed = (expected_date - attempt_date).days

            if days_missed <= grace_days:
                streak += 1
                missed_days += days_missed
            elif freeze.tokens > 0:
                # Use one freeze token to continue streak
                freeze.use_token()
                streak += 1
            else:
                break

        expected_date = attempt_date - timedelta(days=1)

    return streak
