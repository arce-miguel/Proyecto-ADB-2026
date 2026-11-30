from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views, views_admin, views_config

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('registro/', views.register_view, name='register'),
    path('recuperar/', views.recover_view, name='recover'),
    path('restablecer/<uidb64>/<token>/', views.reset_confirm, name='reset_confirm'),
    path('salir/', LogoutView.as_view(), name='logout'),

    path('api/instancias/', views.api_list, name='api_list'),
    path('api/instancias/enrolar/', views.api_enroll, name='api_enroll'),
    path('api/instancias/<int:pk>/refrescar/', views.api_refresh, name='api_refresh'),
    path('api/instancias/<int:pk>/actualizar/', views.api_update, name='api_update'),
    path('api/instancias/<int:pk>/operaciones/', views.api_ops, name='api_ops'),

    path('api/instancias/<int:pk>/consultas/', views.api_queries, name='api_queries'),
    path('api/instancias/<int:pk>/consultas/analizar/', views.api_queries_run, name='api_queries_run'),
    path('api/instancias/<int:pk>/respaldos/', views.api_backups, name='api_backups'),
    path('api/instancias/<int:pk>/respaldos/nuevo/', views.api_backup_new, name='api_backup_new'),
    path('api/instancias/<int:pk>/respaldos/restaurar/', views.api_backup_restore, name='api_backup_restore'),
    path('api/instancias/<int:pk>/respaldos/limpiar/', views.api_backup_cleanup, name='api_backup_cleanup'),

    path('api/instancias/<int:pk>/alertas/', views.api_alerts, name='api_alerts'),
    path('api/instancias/<int:pk>/errores/', views.api_errors, name='api_errors'),
    path('api/instancias/<int:pk>/cpu/', views.api_cpu, name='api_cpu'),
    path('api/instancias/<int:pk>/trazas/', views.api_trace, name='api_trace'),
    path('api/instancias/<int:pk>/trazas/accion/', views.api_trace_action, name='api_trace_action'),
    path('api/notificaciones/', views.api_notifications, name='api_notifications'),
    path('api/notificaciones/leer/', views.api_notifications_read, name='api_notifications_read'),

    path('api/instancias/<int:pk>/editar/', views_config.api_instance_edit, name='api_instance_edit'),
    path('api/instancias/<int:pk>/umbrales/', views_config.api_instance_thresholds, name='api_instance_thresholds'),
    path('api/instancias/<int:pk>/eliminar/', views_config.api_instance_delete, name='api_instance_delete'),
    path('api/instancias/<int:pk>/recomendaciones/', views_config.api_recs, name='api_recs'),
    path('api/instancias/<int:pk>/desempeno/', views_config.api_perf, name='api_perf'),
    path('api/instancias/<int:pk>/clasificacion/', views_config.api_classify, name='api_classify'),
    path('api/instancias/<int:pk>/clasificacion/accion/', views_config.api_classify_action, name='api_classify_action'),
    path('api/instancias/<int:pk>/predicciones/', views_config.api_predictions, name='api_predictions'),

    path('api/usuarios/', views_admin.api_users, name='api_users'),
    path('api/usuarios/guardar/', views_admin.api_user_save, name='api_user_save'),
    path('api/usuarios/<int:pk>/habilitar/', views_admin.api_user_toggle, name='api_user_toggle'),
    path('api/usuarios/<int:pk>/restablecer/', views_admin.api_user_reset, name='api_user_reset'),
    path('api/usuarios/<int:pk>/eliminar/', views_admin.api_user_delete, name='api_user_delete'),
    path('api/bitacora/', views_admin.api_audit, name='api_audit'),
    path('api/cuenta/contrasena/', views_admin.api_change_password, name='api_change_password'),
]
