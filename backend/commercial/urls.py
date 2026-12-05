from django.urls import path

from .views import LeadDetail, LeadList, QuoteDetail, QuoteList, QuoteOrder, QuotePDF, QuoteTransition

urlpatterns = [
    path('leads', LeadList.as_view()),
    path('leads/<uuid:pk>', LeadDetail.as_view()),
    path('quotations', QuoteList.as_view()),
    path('quotations/<uuid:pk>', QuoteDetail.as_view()),
    path('quotations/<uuid:pk>/status', QuoteTransition.as_view()),
    path('quotations/<uuid:pk>/order', QuoteOrder.as_view()),
    path('quotations/<uuid:pk>/pdf', QuotePDF.as_view()),
]
