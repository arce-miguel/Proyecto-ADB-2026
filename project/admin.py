from django.contrib import admin

from .models import ActivityLog, Alert, InstanceAccess, UserProfile, DbSetting, ErrorEvent, Instance, Metric, Operation, QueryAnalysis, StorageSnapshot, TraceEvent

admin.site.register(Instance)
admin.site.register(StorageSnapshot)
admin.site.register(Metric)
admin.site.register(DbSetting)
admin.site.register(Operation)
admin.site.register(QueryAnalysis)
admin.site.register(Alert)
admin.site.register(ErrorEvent)
admin.site.register(TraceEvent)
admin.site.register(UserProfile)
admin.site.register(InstanceAccess)
admin.site.register(ActivityLog)
