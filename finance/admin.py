from django.contrib import admin
from .models import *


admin.site.register(AdminWallet)
admin.site.register(Bank)
admin.site.register(Wallet)
admin.site.register(UserWallet)
admin.site.register(BankGrade)
admin.site.register(UserGrade)
admin.site.register(Transaction)
admin.site.register(Loan)
admin.site.register(Installment)
admin.site.register(Penalty)
admin.site.register(Address)
admin.site.register(Ticket)
admin.site.register(TicketMessage)

