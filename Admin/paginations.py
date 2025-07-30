from rest_framework.pagination import LimitOffsetPagination


class UserPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 20


class TicketPagination(LimitOffsetPagination):
    default_limit = 5
    max_limit = 10


class TransactionPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 20


class InstallmentPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 20


class UserGradePagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 20


class LoanPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 20
