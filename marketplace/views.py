from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Q, Avg, Count
from django.db.models.functions import TruncMonth
from django.core.paginator import Paginator
from django.utils import timezone
import datetime

from .models import (
    Professional, Category, Review, Service, Booking,
    Message, Subscription, SubscriptionPlan, Availability,Notification
)
from .forms import ProfessionalRegistrationForm, ClientRegistrationForm, ReviewForm


# ────────────────────────────────────────────────────────────────────────────
# HOME & PROFESSIONALS
# ────────────────────────────────────────────────────────────────────────────

def home(request):
    categories = Category.objects.all()[:8]
    professionals = Professional.objects.filter(is_active=True, is_verified=True).order_by('-rating')[:8]
    return render(request, 'marketplace/home.html', {
        'categories': categories,
        'professionals': professionals,
    })


def professionals_list(request):
    professionals = Professional.objects.filter(is_active=True, is_verified=True)
    categories = Category.objects.all()

    search_query = request.GET.get('search', '')
    if search_query:
        professionals = professionals.filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(bio__icontains=search_query)
        )

    category_id = request.GET.get('category')
    if category_id:
        professionals = professionals.filter(category_id=category_id)

    location = request.GET.get('location', '')
    if location:
        professionals = professionals.filter(location__icontains=location)

    sort_by = request.GET.get('sort', '-rating')
    sort_options = {
        '-rating': '-rating',
        '-review_count': '-review_count',
        'name': 'user__first_name',
        'location': 'location',
    }
    professionals = professionals.order_by(sort_options.get(sort_by, '-rating'))

    paginator = Paginator(professionals, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'marketplace/professionals_list.html', {
        'page_obj': page_obj,
        'professionals': page_obj.object_list,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_id,
        'selected_location': location,
        'total_count': paginator.count,
    })


def professional_detail(request, pk):
    professional = get_object_or_404(Professional, pk=pk, is_active=True)
    services = professional.services.all()
    reviews = professional.reviews.filter(is_approved=True)[:10]

    user_review = None
    can_review = False
    if request.user.is_authenticated:
        user_review = professional.reviews.filter(client=request.user).first()
        can_review = professional.bookings.filter(
            client=request.user, status='completed'
        ).exists() and not user_review

    return render(request, 'marketplace/professional_detail.html', {
        'professional': professional,
        'services': services,
        'reviews': reviews,
        'user_review': user_review,
        'can_review': can_review,
        'average_rating': professional.rating,
        'total_reviews': professional.review_count,
    })


# ────────────────────────────────────────────────────────────────────────────
# AUTHENTICATION
# ────────────────────────────────────────────────────────────────────────────

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            
            # Redirection intelligente
            if user.is_staff:
                return redirect('admin_dashboard')
            elif hasattr(user, 'professional') and user.professional:
                return redirect('professional_dashboard')
            else:
                next_url = request.GET.get('next', 'home')
                return redirect(next_url)
        else:
            messages.error(request, 'Identifiants invalides')

    return render(request, 'marketplace/auth/login.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'Vous avez été déconnecté.')
    return redirect('home')


def register_view(request):
    categories = Category.objects.all()

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        user_type = request.POST.get('user_type', 'client')
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')
        username  = request.POST.get('username', '')
        email     = request.POST.get('email', '')
        first_name = request.POST.get('first_name', '')
        last_name  = request.POST.get('last_name', '')

        if password1 != password2:
            messages.error(request, 'Les mots de passe ne correspondent pas.')
            return render(request, 'marketplace/auth/register.html', {'categories': categories})

        if User.objects.filter(username=username).exists():
            messages.error(request, "Ce nom d'utilisateur est déjà pris.")
            return render(request, 'marketplace/auth/register.html', {'categories': categories})

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Cet email est déjà utilisé.')
            return render(request, 'marketplace/auth/register.html', {'categories': categories})

        user = User.objects.create_user(
            username=username, password=password1,
            email=email, first_name=first_name, last_name=last_name,
        )

        if user_type == 'professional':
            Professional.objects.create(
                user=user,
                category_id=request.POST.get('category') or None,
                location=request.POST.get('location', ''),
                bio=request.POST.get('bio', ''),
                phone=request.POST.get('phone', ''),
                profile_image=request.FILES.get('profile_image'),
                is_active=True,
                is_verified=False,
                is_pending_approval=True,
            )
            messages.success(request, 'Compte professionnel créé ! Bienvenue sur votre dashboard.')
            login(request, user)
            return redirect('professional_dashboard')
        else:
            messages.success(request, 'Compte client créé avec succès !')
            login(request, user)
            return redirect('home')

    return render(request, 'marketplace/auth/register.html', {'categories': categories})


# ────────────────────────────────────────────────────────────────────────────
# BOOKING (Réservations)
# ────────────────────────────────────────────────────────────────────────────

@login_required
def booking_view(request, pk):
    professional = get_object_or_404(Professional, pk=pk)
    services = Service.objects.filter(professional=professional)
    return render(request, 'marketplace/booking.html', {
        'professional': professional,
        'services': services,
    })


@login_required
def booking_create(request, pk):
    professional = get_object_or_404(Professional, pk=pk)
    if request.method == 'POST':
        service_id = request.POST.get('service_id')
        date = request.POST.get('date')
        time = request.POST.get('time')
        note = request.POST.get('note', '')

        service = None
        if service_id:
            service = Service.objects.filter(pk=service_id, professional=professional).first()

        try:
            Booking.objects.create(
                client=request.user,
                professional=professional,
                service=service,
                title=f"Réservation avec {professional.name}",
                description=note,
                scheduled_date=f"{date}T{time}",
                status='pending',
                total_price=service.price if service else None,
            )
            messages.success(request, f'Réservation confirmée avec {professional.name} !')
            return redirect('booking_success', pk=pk)
        except Exception as e:
            messages.error(request, f'Erreur: {str(e)}')
            return redirect('booking', pk=pk)

    return redirect('booking', pk=pk)


@login_required
def booking_success(request, pk):
    professional = get_object_or_404(Professional, pk=pk)
    booking = Booking.objects.filter(
        client=request.user, professional=professional
    ).order_by('-created_at').first()
    return render(request, 'marketplace/booking_success.html', {
        'professional': professional,
        'booking': booking,
    })


@login_required
def my_bookings(request):
    bookings = Booking.objects.filter(client=request.user).select_related(
        'professional', 'service'
    ).order_by('-created_at')
    return render(request, 'marketplace/my_bookings.html', {'bookings': bookings})


# ────────────────────────────────────────────────────────────────────────────
# CHAT & MESSAGES
# ────────────────────────────────────────────────────────────────────────────

def _build_conversations(current_user):
    sent_to = Message.objects.filter(sender=current_user).values_list('receiver', flat=True).distinct()
    received_from = Message.objects.filter(receiver=current_user).values_list('sender', flat=True).distinct()
    partner_ids = set(list(sent_to) + list(received_from))

    conversations = []
    for uid in partner_ids:
        u = User.objects.get(pk=uid)
        last_msg = Message.objects.filter(
            Q(sender=current_user, receiver=u) | Q(sender=u, receiver=current_user)
        ).order_by('-created_at').first()
        unread = Message.objects.filter(sender=u, receiver=current_user, is_read=False).count()
        conversations.append({'other_user': u, 'last_message': last_msg, 'unread_count': unread})

    conversations.sort(
        key=lambda c: c['last_message'].created_at if c['last_message'] else timezone.now(),
        reverse=True
    )
    return conversations, partner_ids


@login_required
def conversations_view(request):
    conversations, _ = _build_conversations(request.user)
    return render(request, 'marketplace/conversations.html', {'conversations': conversations})


@login_required
def chat_view(request, user_id):
    other_user = get_object_or_404(User, pk=user_id)
    if other_user == request.user:
        return redirect('conversations')

    Message.objects.filter(sender=other_user, receiver=request.user, is_read=False).update(is_read=True)

    chat_messages = Message.objects.filter(
        Q(sender=request.user, receiver=other_user) |
        Q(sender=other_user, receiver=request.user)
    ).order_by('created_at')

    conversations, partner_ids = _build_conversations(request.user)
    if other_user.pk not in partner_ids:
        conversations.insert(0, {'other_user': other_user, 'last_message': None, 'unread_count': 0})

    return render(request, 'marketplace/chat.html', {
        'other_user': other_user,
        'messages': chat_messages,
        'conversations': conversations,
    })


@login_required
def send_message(request, user_id):
    other_user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        if content:
            Message.objects.create(sender=request.user, receiver=other_user, content=content)
    return redirect('chat', user_id=user_id)


# ────────────────────────────────────────────────────────────────────────────
# REVIEWS
# ────────────────────────────────────────────────────────────────────────────


@login_required
def create_review(request, professional_id):
    professional = get_object_or_404(Professional, pk=professional_id)

    has_booking = Booking.objects.filter(
        client=request.user, professional=professional, status='completed'
    ).exists()

    if not has_booking:
        messages.error(request, 'Vous devez avoir complété une réservation pour laisser un avis.')
        return redirect('professional_detail', pk=professional_id)

    if Review.objects.filter(client=request.user, professional=professional).exists():
        messages.warning(request, 'Vous avez déjà laissé un avis.')
        return redirect('professional_detail', pk=professional_id)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.professional = professional
            review.client = request.user
            review.is_approved = None
            review.save()
            messages.success(request, 'Votre avis a été soumis et sera visible après validation par nos modérateurs.')
            return redirect('professional_detail', pk=professional_id)
    else:
        form = ReviewForm()

    return render(request, 'marketplace/create_review.html', {
        'form': form, 'professional': professional,
    })


def _recalc_rating(professional):
    """Recalcule la note à partir des avis approuvés uniquement."""
    approved = professional.reviews.filter(is_approved=True)
    count = approved.count()
    if count:
        professional.rating = round(sum(r.rating for r in approved) / count, 1)
        professional.review_count = count
    else:
        professional.rating = 0.0
        professional.review_count = 0
    professional.save(update_fields=['rating', 'review_count'])

def create_notification(recipient, notification_type, title, message, booking=None, review=None, sender=None):
    """Créer une notification"""
    Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        booking=booking,
        review=review,
        sender=sender,
    )
# ────────────────────────────────────────────────────────────────────────────
# PROFESSIONAL DASHBOARD
# ────────────────────────────────────────────────────────────────────────────

@login_required
def professional_dashboard(request):
    # Use filter instead of direct relationship to avoid caching issues
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        messages.error(request, 'Accès réservé aux professionnels.')
        return redirect('home')

    try:
        subscription = professional.subscription
    except Subscription.DoesNotExist:
        subscription = None

    pending_bookings   = professional.bookings.filter(status='pending').order_by('-created_at')
    confirmed_bookings = professional.bookings.filter(status='confirmed').order_by('-created_at')
    unread_messages    = Message.objects.filter(receiver=request.user, is_read=False).count()
    availabilities     = professional.availabilities.all()

    stats = {
        'total_bookings':    professional.bookings.count(),
        'pending_bookings':  pending_bookings.count(),
        'confirmed_bookings':confirmed_bookings.count(),
        'total_reviews':     professional.review_count,
        'rating':            professional.rating,
        'unread_messages':   unread_messages,
    }

    return render(request, 'marketplace/dashboard/professional_dashboard.html', {
        'professional':     professional,
        'subscription':     subscription,
        'pending_bookings': pending_bookings[:5],
        'confirmed_bookings': confirmed_bookings[:5],
        'availabilities':   availabilities,
        'stats':            stats,
    })


@login_required
def professional_bookings(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    status = request.GET.get('status', 'all')
    bookings = professional.bookings.all() if status == 'all' else professional.bookings.filter(status=status)
    bookings = bookings.select_related('client', 'service').order_by('-created_at')

    return render(request, 'marketplace/dashboard/professional_bookings.html', {
        'bookings': bookings,
        'professional': professional,
        'current_status': status,
    })


@login_required

@login_required
def approve_booking(request, booking_id):
    try:
        professional = request.user.professional
    except Professional.DoesNotExist:
        return redirect('home')

    booking = get_object_or_404(Booking, pk=booking_id, professional=professional)

    if request.method == 'POST':
        action = request.POST.get('action', 'confirm')
        status_map = {'confirm': 'confirmed', 'reject': 'cancelled', 'complete': 'completed'}
        if action in status_map:
            booking.status = status_map[action]
            booking.save()
            
            if action == 'confirm':
                create_notification(
                    recipient=booking.client,
                    notification_type='booking_accepted',
                    title='Réservation acceptée! ✅',
                    message=f'{professional.name} a accepté votre réservation du {booking.scheduled_date.strftime("%d/%m/%Y")}',
                    booking=booking,
                    sender=request.user
                )
                messages.success(request, 'Réservation confirmée et notification envoyée au client.')
            elif action == 'reject':
                create_notification(
                    recipient=booking.client,
                    notification_type='booking_rejected',
                    title='Réservation refusée',
                    message=f'{professional.name} a refusé votre réservation.',
                    booking=booking,
                    sender=request.user
                )
                messages.success(request, 'Réservation refusée.')
            elif action == 'complete':
                create_notification(
                    recipient=booking.client,
                    notification_type='booking_completed',
                    title='Réservation terminée',
                    message=f'Votre réservation avec {professional.name} est maintenant terminée. Laissez un avis!',
                    booking=booking,
                    sender=request.user
                )

    return redirect('professional_bookings')


@login_required
def manage_availability(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    availabilities = professional.availabilities.all()

    if request.method == 'POST':
        day        = request.POST.get('day')
        start_time = request.POST.get('start_time')
        end_time   = request.POST.get('end_time')
        if day and start_time and end_time:
            Availability.objects.create(
                professional=professional,
                day_of_week=int(day),
                start_time=start_time,
                end_time=end_time,
                is_available=True,
            )
            messages.success(request, 'Disponibilité ajoutée !')
        return redirect('manage_availability')

    return render(request, 'marketplace/dashboard/manage_availability.html', {
        'professional':  professional,
        'availabilities': availabilities,
        'days': [(0,'Lundi'),(1,'Mardi'),(2,'Mercredi'),(3,'Jeudi'),
                 (4,'Vendredi'),(5,'Samedi'),(6,'Dimanche')],
    })


@login_required
def delete_availability(request, availability_id):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    availability = get_object_or_404(Availability, pk=availability_id, professional=professional)
    availability.delete()
    messages.success(request, 'Disponibilité supprimée !')
    return redirect('manage_availability')


@login_required
def edit_profile(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        messages.error(request, 'Accès réservé aux professionnels.')
        return redirect('home')

    if request.method == 'POST':
        request.user.first_name = request.POST.get('first_name', request.user.first_name).strip()
        request.user.last_name  = request.POST.get('last_name',  request.user.last_name).strip()
        email = request.POST.get('email', '').strip()
        if email and email != request.user.email:
            if User.objects.filter(email=email).exclude(pk=request.user.pk).exists():
                messages.error(request, 'Cet email est déjà utilisé.')
                return redirect('edit_profile')
            request.user.email = email
        request.user.save()

        professional.bio      = request.POST.get('bio', professional.bio).strip()
        professional.location = request.POST.get('location', professional.location).strip()
        professional.phone    = request.POST.get('phone', professional.phone).strip()

        category_id = request.POST.get('category')
        if category_id:
            try:
                professional.category = Category.objects.get(pk=category_id)
            except Category.DoesNotExist:
                pass

        if 'profile_image' in request.FILES:
            professional.profile_image = request.FILES['profile_image']

        if request.POST.get('remove_image') == '1' and professional.profile_image:
            professional.profile_image.delete(save=False)
            professional.profile_image = None

        professional.save()
        messages.success(request, 'Profil mis à jour avec succès !')
        return redirect('edit_profile')

    categories = Category.objects.all()
    return render(request, 'marketplace/dashboard/edit_profile.html', {
        'professional': professional,
        'categories': categories,
    })


@login_required
def professional_subscription(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    try:
        subscription = professional.subscription
    except Subscription.DoesNotExist:
        subscription = None

    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('price')

    return render(request, 'marketplace/dashboard/professional_subscription.html', {
        'professional': professional,
        'subscription': subscription,
        'plans': plans,
    })


# ────────────────────────────────────────────────────────────────────────────
# SERVICES (Gestion par le professionnel)
# ────────────────────────────────────────────────────────────────────────────

@login_required
def manage_services(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    services = professional.services.all().order_by('name')
    return render(request, 'marketplace/dashboard/manage_services.html', {
        'professional': professional,
        'services': services,
    })


@login_required
def add_service(request):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    if request.method == 'POST':
        name           = request.POST.get('name', '').strip()
        description    = request.POST.get('description', '').strip()
        price          = request.POST.get('price', 0)
        duration_hours = request.POST.get('duration_hours', 1)

        if name:
            Service.objects.create(
                professional=professional,
                name=name,
                description=description,
                price=price,
                duration_hours=duration_hours,
            )
            messages.success(request, f'Service « {name} » ajouté !')

    return redirect('manage_services')


@login_required
def edit_service(request, service_id):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    service = get_object_or_404(Service, pk=service_id, professional=professional)

    if request.method == 'POST':
        service.name           = request.POST.get('name', service.name).strip()
        service.description    = request.POST.get('description', service.description).strip()
        service.price          = request.POST.get('price', service.price)
        service.duration_hours = request.POST.get('duration_hours', service.duration_hours)
        service.save()
        messages.success(request, f'Service « {service.name} » mis à jour !')

    return redirect('manage_services')


@login_required
def delete_service(request, service_id):
    professional = Professional.objects.filter(user=request.user).first()
    if not professional:
        return redirect('home')

    service = get_object_or_404(Service, pk=service_id, professional=professional)
    if request.method == 'POST':
        name = service.name
        service.delete()
        messages.success(request, f'Service « {name} » supprimé.')

    return redirect('manage_services')


# ════════════════════════════════════════════════════════════════════════════
# ADMIN DASHBOARD
# ════════════════════════════════════════════════════════════════════════════

def _admin_required(request):
    """Renvoie True si l'utilisateur est staff, False + redirect sinon."""
    if not request.user.is_authenticated or not request.user.is_staff:
        messages.error(request, 'Accès réservé aux administrateurs.')
        return False
    return True


@login_required
def admin_dashboard(request):
    if not _admin_required(request):
        return redirect('home')

    now   = timezone.now()
    today = now.date()

    total_professionals = Professional.objects.count()
    total_clients       = User.objects.filter(professional__isnull=True).count()

    pending_professionals_qs  = Professional.objects.filter(is_pending_approval=True).select_related('user', 'category')
    recent_bookings           = Booking.objects.select_related('client', 'professional').order_by('-created_at')[:6]
    pending_reviews_qs        = Review.objects.filter(is_approved__isnull=True).select_related('client', 'professional')
    recent_subscriptions      = Subscription.objects.select_related('professional').order_by('-start_date')[:6]

    total_revenue    = sum((b.total_price or Decimal('0')) for b in Booking.objects.filter(status='completed'))
    commission_total = total_revenue * Decimal('0.10')

    context = {
        # KPI
        'pending_professionals_count':  pending_professionals_qs.count(),
        'approved_professionals_count': Professional.objects.filter(is_verified=True, is_active=True).count(),
        'total_bookings_count':         Booking.objects.count(),
        'pending_bookings_count':       Booking.objects.filter(status='pending').count(),
        'pending_reviews_count':        pending_reviews_qs.count(),
        'active_subscriptions_count':   Subscription.objects.filter(payment_status='paid', is_active=True).count(),
        'total_clients_count':          total_clients,
        'total_revenue':                total_revenue,
        'commission_total':             commission_total,
        'avg_rating':                   round(Review.objects.aggregate(Avg('rating'))['rating__avg'] or 0, 1),
        # Listes
        'pending_professionals':  pending_professionals_qs[:5],
        'recent_bookings':        recent_bookings,
        'pending_reviews':        pending_reviews_qs[:4],
        'recent_subscriptions':   recent_subscriptions,
        'now': now,
    }
    return render(request, 'marketplace/admin/dashboard.html', context)


# ── Artisans ────────────────────────────────────────────────────────────────

@login_required
def admin_professionals(request):
    if not _admin_required(request):
        return redirect('home')

    status = request.GET.get('status', 'pending')
    qs = Professional.objects.select_related('user', 'category').order_by('-created_at')

    if status == 'pending':
        qs = qs.filter(is_pending_approval=True)
    elif status == 'approved':
        qs = qs.filter(is_verified=True, is_pending_approval=False)
    elif status == 'rejected':
        qs = qs.filter(is_verified=False, is_pending_approval=False)
    # 'all' → pas de filtre

    paginator = Paginator(qs, 10)
    page_obj  = paginator.get_page(request.GET.get('page'))

    counts = {
        'all':      Professional.objects.count(),
        'pending':  Professional.objects.filter(is_pending_approval=True).count(),
        'approved': Professional.objects.filter(is_verified=True, is_pending_approval=False).count(),
        'rejected': Professional.objects.filter(is_verified=False, is_pending_approval=False).count(),
    }

    return render(request, 'marketplace/admin/professionals.html', {
        'professionals':   page_obj,
        'page_obj':        page_obj,
        'current_status':  status,
        'total_count':     paginator.count,
        'counts':          counts,
        'pending_professionals_count': counts['pending'],
    })


@login_required
def admin_approve_professional(request, professional_id):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_professionals')

    pro    = get_object_or_404(Professional, id=professional_id)
    action = request.POST.get('action')

    if action == 'approve':
        pro.is_pending_approval = False
        pro.is_verified         = True
        pro.is_active           = True
        pro.approval_date       = timezone.now()
        pro.rejection_reason    = ''
        pro.save()
        messages.success(request, f'✓ {pro.name} a été approuvé.')
    elif action == 'reject':
        pro.is_pending_approval = False
        pro.is_verified         = False
        pro.rejection_reason    = request.POST.get('rejection_reason', '')
        pro.save()
        messages.warning(request, f'✕ {pro.name} a été rejeté.')
    elif action == 'suspend':
        pro.is_active   = False
        pro.is_verified = False
        pro.save()
        messages.warning(request, f'⏸ {pro.name} a été suspendu.')

    return redirect(request.META.get('HTTP_REFERER', 'admin_professionals'))


# ── Réservations ─────────────────────────────────────────────────────────────

@login_required
def admin_bookings(request):
    if not _admin_required(request):
        return redirect('home')

    status = request.GET.get('status', 'all')
    qs = Booking.objects.select_related('client', 'professional', 'service').order_by('-created_at')
    if status != 'all':
        qs = qs.filter(status=status)

    status_tabs = [
        ('all',         'Toutes',     Booking.objects.count()),
        ('pending',     'En attente', Booking.objects.filter(status='pending').count()),
        ('confirmed',   'Confirmées', Booking.objects.filter(status='confirmed').count()),
        ('in_progress', 'En cours',   Booking.objects.filter(status='in_progress').count()),
        ('completed',   'Terminées',  Booking.objects.filter(status='completed').count()),
        ('cancelled',   'Annulées',   Booking.objects.filter(status='cancelled').count()),
    ]

    paginator = Paginator(qs, 12)
    page_obj  = paginator.get_page(request.GET.get('page'))

    return render(request, 'marketplace/admin/bookings.html', {
        'bookings':       page_obj,
        'page_obj':       page_obj,
        'current_status': status,
        'total_count':    paginator.count,
        'status_tabs':    status_tabs,
        'pending_bookings_count': Booking.objects.filter(status='pending').count(),
    })


@login_required
def admin_booking_action(request, booking_id):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_bookings')

    booking = get_object_or_404(Booking, id=booking_id)
    action  = request.POST.get('action')
    status_map = {'confirm': 'confirmed', 'cancel': 'cancelled', 'complete': 'completed'}

    if action in status_map:
        booking.status = status_map[action]
        booking.save()
        messages.success(request, f'Réservation mise à jour.')

    return redirect(request.META.get('HTTP_REFERER', 'admin_bookings'))


# ── Avis ─────────────────────────────────────────────────────────────────────

@login_required
def admin_reviews(request):
    if not _admin_required(request):
        return redirect('home')

    status = request.GET.get('status', 'pending')
    qs = Review.objects.select_related('client', 'professional').order_by('-created_at')

    if status == 'pending':
        qs = qs.filter(is_approved__isnull=True)
    elif status == 'approved':
        qs = qs.filter(is_approved=True)
    elif status == 'rejected':
        qs = qs.filter(is_approved=False)

    counts = {
        'all':      Review.objects.count(),
        'pending':  Review.objects.filter(is_approved__isnull=True).count(),
        'approved': Review.objects.filter(is_approved=True).count(),
        'rejected': Review.objects.filter(is_approved=False).count(),
    }

    paginator = Paginator(qs, 10)
    page_obj  = paginator.get_page(request.GET.get('page'))

    return render(request, 'marketplace/admin/reviews.html', {
        'reviews':        page_obj,
        'page_obj':       page_obj,
        'current_status': status,
        'total_count':    paginator.count,
        'counts':         counts,
        'pending_reviews_count': counts['pending'],
    })
@login_required
def admin_review_action(request, review_id):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_reviews')

    review = get_object_or_404(Review, id=review_id)
    action = request.POST.get('action')

    if action == 'approve':
        review.is_approved = True
        review.save()
        _recalc_rating(review.professional)
        
        create_notification(
            recipient=review.client,
            notification_type='review_approved',
            title='Votre avis a été approuvé ✅',
            message=f'Votre avis sur {review.professional.name} a été approuvé et est maintenant visible.',
            review=review,
        )
        messages.success(request, '✓ Avis approuvé et notification envoyée.')
        
    elif action == 'reject':
        review.is_approved = False
        review.save()
        _recalc_rating(review.professional)
        
        create_notification(
            recipient=review.client,
            notification_type='review_rejected',
            title='Votre avis a été rejeté',
            message=f'Votre avis sur {review.professional.name} n\'a pas passé la modération.',
            review=review,
        )
        messages.warning(request, '✕ Avis rejeté et notification envoyée.')
        
    elif action == 'delete':
        pro = review.professional
        review.delete()
        _recalc_rating(pro)
        messages.warning(request, '🗑 Avis supprimé.')

    return redirect(request.META.get('HTTP_REFERER', 'admin_reviews'))



# ── Abonnements ───────────────────────────────────────────────────────────────

@login_required
def admin_subscriptions(request):
    if not _admin_required(request):
        return redirect('home')

    payment = request.GET.get('payment', 'all')
    qs = Subscription.objects.select_related('professional').order_by('-start_date')
    if payment != 'all':
        qs = qs.filter(payment_status=payment)

    counts = {
        'all':     Subscription.objects.count(),
        'paid':    Subscription.objects.filter(payment_status='paid').count(),
        'pending': Subscription.objects.filter(payment_status='pending').count(),
        'expired': Subscription.objects.filter(payment_status='expired').count(),
    }

    paginator = Paginator(qs, 15)
    page_obj  = paginator.get_page(request.GET.get('page'))

    return render(request, 'marketplace/admin/subscriptions.html', {
        'subscriptions':   page_obj,
        'page_obj':        page_obj,
        'current_payment': payment,
        'counts':          counts,
    })


@login_required
def admin_subscription_action(request, subscription_id):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_subscriptions')

    sub    = get_object_or_404(Subscription, id=subscription_id)
    action = request.POST.get('action')

    if action == 'mark_paid':
        sub.payment_status = 'paid'
        sub.is_active      = True
        sub.save()
        messages.success(request, f'✓ Abonnement de {sub.professional.name} marqué payé.')
    elif action == 'mark_expired':
        sub.payment_status = 'expired'
        sub.is_active      = False
        sub.save()
        messages.warning(request, f'Abonnement de {sub.professional.name} expiré.')

    return redirect(request.META.get('HTTP_REFERER', 'admin_subscriptions'))


# ── Plans tarifaires ──────────────────────────────────────────────────────────

@login_required
def admin_plans(request):
    if not _admin_required(request):
        return redirect('home')

    plans = SubscriptionPlan.objects.order_by('price')
    return render(request, 'marketplace/admin/plans.html', {'plans': plans})


@login_required
def admin_plan_create(request):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_plans')

    SubscriptionPlan.objects.create(
        name        = request.POST.get('name', '').strip(),
        price       = request.POST.get('price', 0),
        description = request.POST.get('description', '').strip(),
        features    = request.POST.get('features', '').strip(),
        is_active   = True,
    )
    messages.success(request, 'Plan créé avec succès.')
    return redirect('admin_plans')


@login_required
def admin_plan_action(request, plan_id):
    if not _admin_required(request):
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_plans')

    plan   = get_object_or_404(SubscriptionPlan, id=plan_id)
    action = request.POST.get('action')

    if action == 'activate':
        plan.is_active = True
        plan.save()
        messages.success(request, f'Plan « {plan.name} » activé.')
    elif action == 'deactivate':
        plan.is_active = False
        plan.save()
        messages.warning(request, f'Plan « {plan.name} » désactivé.')
    elif action == 'edit':
        plan.name        = request.POST.get('name', plan.name).strip()
        plan.price       = request.POST.get('price', plan.price)
        plan.description = request.POST.get('description', plan.description).strip()
        plan.features    = request.POST.get('features', plan.features).strip()
        plan.save()
        messages.success(request, f'Plan « {plan.name} » mis à jour.')

    return redirect('admin_plans')
@login_required
def notifications_view(request):
    """Afficher les notifications de l'utilisateur"""
    notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')
    
    unread = notifications.filter(is_read=False)
    unread.update(is_read=True)
    
    return render(request, 'marketplace/notifications.html', {
        'notifications': notifications,
        'unread_count': notifications.filter(is_read=False).count(),
    })

@login_required
def get_unread_count(request):
    """API endpoint pour obtenir le nombre de notifications non lues"""
    from django.http import JsonResponse
    count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({'unread_count': count})
@login_required
def upgrade_subscription(request):
    """Mettre à jour l'abonnement du professionnel"""
    try:
        professional = request.user.professional
    except Professional.DoesNotExist:
        messages.error(request, 'Accès réservé aux professionnels.')
        return redirect('home')

    if request.method == 'POST':
        plan_id = request.POST.get('plan_id')
        plan = get_object_or_404(SubscriptionPlan, id=plan_id)
        
        try:
            subscription = professional.subscription
            # Modifier l'abonnement existant
            subscription.plan = plan.name.lower()
            subscription.payment_status = 'pending'
            subscription.save()
            messages.success(request, f'Plan changé vers {plan.name}. Procédez au paiement.')
        except Subscription.DoesNotExist:
            # Créer nouvel abonnement
            import datetime
            Subscription.objects.create(
                professional=professional,
                plan=plan.name.lower(),
                renewal_date=datetime.date.today() + datetime.timedelta(days=30),
                payment_status='pending',
                is_active=False,
            )
            messages.success(request, f'Plan {plan.name} sélectionné. Procédez au paiement.')
    
    return redirect('professional_subscription')