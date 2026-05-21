from django.urls import path
from . import views

urlpatterns = [

    # ═══════════════════════════════════════════════════════════════════════════
    # 🏠 PAGES PUBLIQUES
    # ═══════════════════════════════════════════════════════════════════════════

    path('', views.home, name='home'),
    path('professionals/', views.professionals_list, name='professionals_list'),
    path('professional/<int:pk>/', views.professional_detail, name='professional_detail'),


    # ═══════════════════════════════════════════════════════════════════════════
    # 🔐 AUTHENTIFICATION
    # ═══════════════════════════════════════════════════════════════════════════

    path('auth/login/',    views.login_view,    name='login'),
    path('auth/logout/',   views.logout_view,   name='logout'),
    path('auth/register/', views.register_view, name='register'),


    # ═══════════════════════════════════════════════════════════════════════════
    # 💰 RÉSERVATIONS (Clients)
    # ═══════════════════════════════════════════════════════════════════════════

    path('professionals/<int:pk>/book/',          views.booking_view,    name='booking'),
    path('professionals/<int:pk>/book/create/',   views.booking_create,  name='booking_create'),
    path('professionals/<int:pk>/book/success/',  views.booking_success, name='booking_success'),
    path('mes-reservations/',                     views.my_bookings,     name='my_bookings'),


    # ═══════════════════════════════════════════════════════════════════════════
    # 💬 MESSAGES & CHAT
    # ═══════════════════════════════════════════════════════════════════════════

    path('conversations/',           views.conversations_view, name='conversations'),
    path('chat/<int:user_id>/',      views.chat_view,          name='chat'),
    path('chat/<int:user_id>/send/', views.send_message,       name='send_message'),


    # ═══════════════════════════════════════════════════════════════════════════
    # ⭐ AVIS
    # ═══════════════════════════════════════════════════════════════════════════

    path('professional/<int:professional_id>/review/', views.create_review, name='create_review'),


    # ═══════════════════════════════════════════════════════════════════════════
    # 👨‍💼 DASHBOARD PROFESSIONNEL
    # ═══════════════════════════════════════════════════════════════════════════

    path('dashboard/professional/',
         views.professional_dashboard, name='professional_dashboard'),
    path('dashboard/professional/bookings/',
         views.professional_bookings, name='professional_bookings'),
    path('dashboard/professional/booking/<int:booking_id>/approve/',
         views.approve_booking, name='approve_booking'),
    path('dashboard/professional/availability/',
         views.manage_availability, name='manage_availability'),
    path('dashboard/professional/availability/<int:availability_id>/delete/',
         views.delete_availability, name='delete_availability'),
    path('dashboard/professional/subscription/',
         views.professional_subscription, name='professional_subscription'),
    path('dashboard/professional/edit-profile/',
         views.edit_profile, name='edit_profile'),

    # ── Services ────────────────────────────────────────────────────────────
    path('dashboard/professional/services/',
         views.manage_services, name='manage_services'),
    path('dashboard/professional/services/add/',
         views.add_service, name='add_service'),
    path('dashboard/professional/services/<int:service_id>/edit/',
         views.edit_service, name='edit_service'),
    path('dashboard/professional/services/<int:service_id>/delete/',
         views.delete_service, name='delete_service'),


    # ═══════════════════════════════════════════════════════════════════════════
    # 👨‍⚖️  DASHBOARD ADMIN  (réservé is_staff)
    # ═══════════════════════════════════════════════════════════════════════════

    # Hub principal
    path('admin-panel/',
         views.admin_dashboard, name='admin_dashboard'),

    # ── Artisans ────────────────────────────────────────────────────────────
    path('admin-panel/professionals/',
         views.admin_professionals, name='admin_professionals'),
    path('admin-panel/professionals/<int:professional_id>/action/',
         views.admin_approve_professional, name='admin_approve_professional'),

    # ── Réservations ────────────────────────────────────────────────────────
    path('admin-panel/bookings/',
         views.admin_bookings, name='admin_bookings'),
    path('admin-panel/bookings/<int:booking_id>/action/',
         views.admin_booking_action, name='admin_booking_action'),

    # ── Avis clients ────────────────────────────────────────────────────────
    path('admin-panel/reviews/',
         views.admin_reviews, name='admin_reviews'),
    path('admin-panel/reviews/<int:review_id>/action/',
         views.admin_review_action, name='admin_review_action'),

    # ── Abonnements ─────────────────────────────────────────────────────────
    path('admin-panel/subscriptions/',
         views.admin_subscriptions, name='admin_subscriptions'),
    path('admin-panel/subscriptions/<int:subscription_id>/action/',
         views.admin_subscription_action, name='admin_subscription_action'),

    # ── Plans tarifaires ────────────────────────────────────────────────────
    path('admin-panel/plans/',
         views.admin_plans, name='admin_plans'),
    path('admin-panel/plans/create/',
         views.admin_plan_create, name='admin_plan_create'),
    path('admin-panel/plans/<int:plan_id>/action/',
         views.admin_plan_action, name='admin_plan_action'),

    path('dashboard/professional/subscription/upgrade/', 
     views.upgrade_subscription, name='upgrade_subscription'),
    path('notifications/',           views.notifications_view, name='notifications'),
    path('api/notifications/count/', views.get_unread_count,   name='get_unread_count'),
]