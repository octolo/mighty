from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.module_loading import import_string

from mighty.applications.address.models import AddressNoBase
from mighty.applications.messenger import choices, send_missive
from mighty.applications.messenger import translates as _
from mighty.applications.messenger.decorators import HeritToMessenger


@HeritToMessenger(
    related_name='missive_to_content_type',
    backend_blank=False,
    backend_null=False,
)
class Missive(AddressNoBase):
    msg_id = models.CharField(max_length=255, blank=True, null=True)
    response = models.TextField(blank=True, null=True, editable=False)
    partner_id = models.CharField(
        max_length=255, blank=True, null=True, editable=False
    )
    code_error = models.CharField(
        max_length=255, blank=True, null=True, editable=False
    )
    trace = models.TextField(blank=True, null=True, editable=False)
    price_config = models.JSONField(default=dict)
    price_info = models.JSONField(default=dict)
    content_str = models.TextField(blank=True, default='')
    secure_1_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='missive_secure_1_content_type',
    )
    secure_1_object_id = models.PositiveIntegerField(null=True, blank=True)
    secure_1 = GenericForeignKey('secure_1_content_type', 'secure_1_object_id')
    secure_1_str = models.TextField(blank=True, default='')
    secure_2_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='missive_secure_2_content_type',
    )
    secure_2_object_id = models.PositiveIntegerField(null=True, blank=True)
    secure_2 = GenericForeignKey('secure_2_content_type', 'secure_2_object_id')
    secure_2_str = models.TextField(blank=True, default='')
    secure_3_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='missive_secure_3_content_type',
    )
    secure_3_object_id = models.PositiveIntegerField(null=True, blank=True)
    secure_3 = GenericForeignKey('secure_3_content_type', 'secure_3_object_id')
    secure_3_str = models.TextField(blank=True, default='')

    class Meta:
        abstract = True
        verbose_name = 'missive'
        verbose_name_plural = 'missives'
        permissions = [('can_check', _.permission_check)]
        ordering = ['-date_create']

    def __str__(self):
        return f'{self.masking} ({self.mode})'

    def need_to_send(self):
        if self.status in {choices.STATUS_PREPARE, choices.STATUS_FILETEST}:
            send_missive(self)

    def clear_errors(self):
        self.trace = None
        self.code_error = None

    def to_sent(self):
        self.clear_errors()
        self.status = choices.STATUS_SENT

    def get_backend(self):
        return import_string(f'{self.backend}.MissiveBackend')(missive=self)

    def check_documents(self):
        return self.get_backend().check_documents()

    def check_status(self):
        backend = self.get_backend()
        return getattr(backend, f'check_{self.mode.lower()}')()

    def get_invoice(self):
        if hasattr(self.get_backend(), 'get_invoice'):
            return self.get_backend().get_invoice()
        return None

    def get_price_infos(self):
        if hasattr(self.get_backend(), 'get_price_infos'):
            return self.get_backend().get_price_infos()
        return {}

    def cancel_missive(self):
        return self.get_backend().cancel()

    def get_prooflist(self):
        return self.get_backend().get_prooflist()

    def get_proof(self, **kwargs):
        return self.get_backend().get_proof(**kwargs)

    def download_proof(self, **kwargs):
        return self.get_backend().download_proof(**kwargs)

    def generate_postal_firstpage(self):
        return self.get_backend().generate_postal_firstpage()

    def download_postal_firstpage(self):
        return self.get_backend().download_postal_firstpage()

    def get_price(self):
        backend = self.get_backend()
        return backend.get_price()

    def get_billed_page(self):
        backend = self.get_backend()
        return backend.get_billed_page()

    def get_external_reference(self):
        backend = self.get_backend()
        return backend.get_external_reference()

    def get_external_status(self):
        backend = self.get_backend()
        return backend.get_external_status()

    def get_class(self):
        backend = self.get_backend()
        return backend.get_class()

    def get_type(self):
        backend = self.get_backend()
        return backend.get_type()

    def get_color(self):
        backend = self.get_backend()
        return backend.get_color()

    @property
    def trace_json(self):
        import ast

        return ast.literal_eval(self.trace) if self.trace else {}

    @property
    def js_admin(self):
        backend = self.get_backend()
        return backend.js_admin

    @property
    def is_read(self):
        return self.status == choices.STATUS_OPEN

    @property
    def url_viewer(self):
        from django.urls import reverse

        return reverse('messenger-email-viewer', args=[self.uid])

    def on_raw_ready(self):
        if not self.target and self.raw_address:
            self.target = self.raw_address
