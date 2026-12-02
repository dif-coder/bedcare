from .permissions import patients_for


def bedcare(request):
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    return {
        'unread_notifications': user.notifications.filter(read_at__isnull=True).count(),
        'my_patients': patients_for(user),
    }
