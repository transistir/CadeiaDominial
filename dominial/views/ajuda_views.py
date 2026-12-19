from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def ajuda(request):
    return render(request, 'dominial/ajuda.html')
