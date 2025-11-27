from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from .forms import CadastroForm, LoginForm
from .models import Restaurante, Cardapio, Avaliacao, DenunciaComentario
from django.db.models import Avg, Count
from datetime import date, timedelta

def landing_view(request):
    if request.user.is_authenticated:
        if request.user.is_admin:
            return redirect('painel_admin')
        else:
            return redirect('home_usuario')
    return render(request, 'core/landing.html')

def cadastro_view(request):
    if request.method == 'POST':
        form = CadastroForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            # Direciona para o fluxo correto
            if user.is_admin:
                return redirect('painel_admin')
            else:
                return redirect('home_usuario')
    else:
        form = CadastroForm()
    return render(request, 'core/cadastro.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = authenticate(
                username=form.cleaned_data.get('username'),
                password=form.cleaned_data.get('password')
            )
            if user is not None:
                login(request, user)
                if user.is_admin:
                    return redirect('painel_admin')
                else:
                    return redirect('home_usuario')
    else:
        form = LoginForm()
    return render(request, 'core/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('login')

def home_usuario(request):
    if not request.user.is_authenticated or request.user.is_admin:
        return redirect('login')
    
    restaurantes = Restaurante.objects.all()
    
    # Adiciona a média de avaliações a cada restaurante
    for restaurante in restaurantes:
        media = Avaliacao.objects.filter(restaurante=restaurante).aggregate(Avg('estrelas'))['estrelas__avg']
        restaurante.media_estrelas = round(media, 1) if media else 0
    
    return render(request, 'core/home_usuario.html', {'restaurantes': restaurantes})

def cardapio_view(request, restaurante_id):
    restaurante = Restaurante.objects.get(id=restaurante_id)
    cardapio = Cardapio.objects.filter(restaurante=restaurante).order_by('-data').first()
    avaliacoes = Avaliacao.objects.filter(restaurante=restaurante, cardapio=cardapio)
    
    # Calcula a média de avaliações deste cardápio
    media = avaliacoes.aggregate(Avg('estrelas'))['estrelas__avg']
    media_estrelas = round(media, 1) if media else 0
    
    return render(request, 'core/cardapio.html', {
        'restaurante': restaurante,
        'cardapio': cardapio,
        'avaliacoes': avaliacoes,
        'media_estrelas': media_estrelas,
    })

def avaliar_bandejao_view(request, restaurante_id, cardapio_id):
    restaurante = get_object_or_404(Restaurante, id=restaurante_id)
    cardapio = get_object_or_404(Cardapio, id=cardapio_id)
    if request.method == 'POST':
        estrelas = int(request.POST.get('estrelas'))
        comentario = request.POST.get('comentario')
        curso = request.user.curso
        Avaliacao.objects.create(
            restaurante=restaurante,
            cardapio=cardapio,
            usuario=request.user,
            estrelas=estrelas,
            comentario=comentario,
            curso=curso
        )
        return redirect('cardapio', restaurante_id=restaurante.id)
    return render(request, 'core/avaliar_bandejao.html', {
        'restaurante': restaurante,
        'cardapio': cardapio,
    })

def denunciar_comentario_view(request, avaliacao_id):
    avaliacao = get_object_or_404(Avaliacao, id=avaliacao_id)
    motivos = [
        ('INDEVIDO', 'Conteúdo indevido'),
        ('OFENSIVO', 'Conteúdo ofensivo'),
        ('SPAM', 'Spam'),
        ('ASSEDIO', 'Assédio'),
        ('OUTROS', 'Outros'),
    ]
    if request.method == 'POST':
        motivo = request.POST.get('motivo')
        DenunciaComentario.objects.create(
            avaliacao=avaliacao,
            usuario=request.user,
            motivo=motivo,
        )
        return redirect('cardapio', restaurante_id=avaliacao.restaurante.id)
    return render(request, 'core/denunciar_comentario.html', {
        'avaliacao': avaliacao,
        'motivos': motivos,
    })

def painel_admin_view(request):
    if not request.user.is_authenticated or not request.user.is_admin:
        return redirect('login')
    restaurantes = Restaurante.objects.all()
    return render(request, 'core/painel_admin.html', {'restaurantes': restaurantes})

def moderar_comentarios_view(request):
    if not request.user.is_authenticated or not request.user.is_admin:
        return redirect('login')

    if request.method == 'POST':
        denuncia_id = int(request.POST.get('denuncia_id'))
        acao = request.POST.get('acao')
        denuncia = DenunciaComentario.objects.get(id=denuncia_id)
        if acao == 'excluir':
            denuncia.avaliacao.delete()
            denuncia.delete()
            return redirect('moderar_comentarios')
        else:
            denuncia.status = 'Improcedente'
            denuncia.save()
            return redirect('moderar_comentarios')

    denuncias = DenunciaComentario.objects.filter(status='Em análise')
    return render(request, 'core/moderar_comentarios.html', {'denuncias': denuncias})


def dashboard_restaurante_view(request, restaurante_id):
    if not request.user.is_authenticated or not request.user.is_admin:
        return redirect('login')
    restaurante = Restaurante.objects.get(id=restaurante_id)
    cardapio = Cardapio.objects.filter(restaurante=restaurante).order_by('-data').first()

    hoje = date.today()
    semana_inicio = hoje - timedelta(days=hoje.weekday())
    semana_fim = semana_inicio + timedelta(days=6)

    avaliacao_hoje = Avaliacao.objects.filter(restaurante=restaurante, cardapio=cardapio, data__date=hoje)
    avaliacao_semana = Avaliacao.objects.filter(
        restaurante=restaurante, 
        cardapio=cardapio, 
        data__date__range=[semana_inicio, semana_fim]
    )

    media_hoje = round(avaliacao_hoje.aggregate(Avg('estrelas'))['estrelas__avg'] or 0, 1)
    media_semana = round(avaliacao_semana.aggregate(Avg('estrelas'))['estrelas__avg'] or 0, 1)
    total_hoje = avaliacao_hoje.count()
    total_semana = avaliacao_semana.count()

    return render(request, 'core/dashboard_restaurante.html', {
        'restaurante': restaurante,
        'cardapio': cardapio,
        'media_hoje': media_hoje,
        'media_semana': media_semana,
        'total_hoje': total_hoje,
        'total_semana': total_semana,
    })

def novo_cardapio_view(request, restaurante_id):
    if not request.user.is_authenticated or not request.user.is_admin:
        return redirect('login')
    restaurante = Restaurante.objects.get(id=restaurante_id)
    if request.method == 'POST':
        Cardapio.objects.create(
            restaurante=restaurante,
            data=request.POST.get('data'),
            tipo_refeicao=request.POST.get('tipo_refeicao'),
            prato_principal=request.POST.get('prato_principal'),
            opcao_vegetariana=request.POST.get('opcao_vegetariana'),
            guarnicao=request.POST.get('guarnicao'),
            saladas=request.POST.get('saladas'),
            sobremesa=request.POST.get('sobremesa')
        )
        return redirect('dashboard_restaurante', restaurante_id=restaurante.id)
    return render(request, 'core/novo_cardapio.html', {'restaurante': restaurante})

@login_required
def moderar_denuncias_view(request):
    if not request.user.is_admin:
        return redirect('login')
    denuncias = DenunciaComentario.objects.filter(status='Em análise')
    if request.method == "POST":
        denuncia_id = int(request.POST.get('denuncia_id'))
        acao = request.POST.get('acao')
        denuncia = DenunciaComentario.objects.get(id=denuncia_id)
        if acao == "excluir":
            denuncia.status = "Procedente"
            denuncia.avaliacao.delete()  # Apaga o comentário denunciado
        else:
            denuncia.status = "Improcedente"
        denuncia.save()
    return render(request, 'core/moderar_comentarios.html', {'denuncias': denuncias})