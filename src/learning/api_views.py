import json
from decimal import Decimal
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone
from django.db.models import Avg, Count, Sum
from core.tenant_context import get_current_tenant
from .models import LearningCategory, LearningVideo, LearningProgress, LearningQuestion, LearningComment, LearningRating
from django.contrib.auth import get_user_model

User = get_user_model()

def check_tenant(request, obj):
    """Ensure the user belongs to the tenant of the object if tenant is set."""
    if hasattr(obj, 'tenant') and obj.tenant and request.user.is_authenticated:
        if hasattr(request.user, 'tenant') and request.user.tenant != obj.tenant:
            return False
    return True

@login_required
@require_GET
def get_categories_and_videos(request):
    tenant = getattr(request.user, 'tenant', None)
    categories = LearningCategory.objects.filter(active=True)
    videos = LearningVideo.objects.filter(active=True)

    # Get user progress
    progress_map = {}
    progress_records = LearningProgress.objects.filter(user=request.user)
    for p in progress_records:
        progress_map[p.video_id] = {
            'last_position_seconds': p.last_position_seconds,
            'completion_percentage': float(p.completion_percentage),
            'total_watch_time_seconds': p.total_watch_time_seconds,
        }

    categories_data = []
    for cat in categories:
        cat_videos = videos.filter(category=cat)
        videos_data = []
        for vid in cat_videos:
            prog = progress_map.get(vid.id, {
                'last_position_seconds': 0,
                'completion_percentage': 0.0,
                'total_watch_time_seconds': 0
            })
            videos_data.append({
                'id': vid.id,
                'title': vid.title,
                'slug': vid.slug,
                'description': vid.description,
                'thumbnail_url': vid.thumbnail_url,
                'video_url': vid.video_url,
                'duration_seconds': vid.duration_seconds,
                'display_order': vid.display_order,
                'progress': prog
            })
        
        categories_data.append({
            'id': cat.id,
            'name': cat.name,
            'description': cat.description,
            'display_order': cat.display_order,
            'videos': videos_data
        })

    # Find Continue Watching
    continue_watching = []
    recent_progress = LearningProgress.objects.filter(user=request.user).order_by('-last_watched_date')
    for p in recent_progress:
        # Only show if not fully completed (or just show recently watched)
        if p.completion_percentage < 100:
            vid = p.video
            continue_watching.append({
                'id': vid.id,
                'title': vid.title,
                'category_name': vid.category.name,
                'thumbnail_url': vid.thumbnail_url,
                'duration_seconds': vid.duration_seconds,
                'progress': {
                    'last_position_seconds': p.last_position_seconds,
                    'completion_percentage': float(p.completion_percentage),
                }
            })
            if len(continue_watching) >= 3:
                break

    # Popular Videos (highest ratings or views/progress records)
    popular_videos = []
    popular_vids_qs = LearningVideo.objects.filter(active=True).annotate(
        views_count=Count('progress_records'),
        avg_rate=Avg('ratings__rating')
    ).order_by('-views_count', '-avg_rate')[:4]
    
    for vid in popular_vids_qs:
        prog = progress_map.get(vid.id, {'completion_percentage': 0.0})
        popular_videos.append({
            'id': vid.id,
            'title': vid.title,
            'category_name': vid.category.name,
            'thumbnail_url': vid.thumbnail_url,
            'duration_seconds': vid.duration_seconds,
            'avg_rating': float(vid.avg_rate) if vid.avg_rate else 0.0,
            'progress': prog
        })

    # Recently Added
    recently_added = []
    recent_vids_qs = LearningVideo.objects.filter(active=True).order_by('-created_date')[:4]
    for vid in recent_vids_qs:
        prog = progress_map.get(vid.id, {'completion_percentage': 0.0})
        recently_added.append({
            'id': vid.id,
            'title': vid.title,
            'category_name': vid.category.name,
            'thumbnail_url': vid.thumbnail_url,
            'duration_seconds': vid.duration_seconds,
            'progress': prog
        })

    return JsonResponse({
        'categories': categories_data,
        'continue_watching': continue_watching,
        'popular_videos': popular_videos,
        'recently_added': recently_added
    })


@login_required
@require_GET
def get_video_details(request, video_id):
    try:
        video = LearningVideo.objects.get(pk=video_id, active=True)
    except LearningVideo.DoesNotExist:
        return JsonResponse({'error': 'Video not found'}, status=404)

    # Progress
    progress_obj = LearningProgress.objects.filter(user=request.user, video=video).first()
    progress_data = {
        'last_position_seconds': progress_obj.last_position_seconds if progress_obj else 0,
        'completion_percentage': float(progress_obj.completion_percentage) if progress_obj else 0.0,
        'total_watch_time_seconds': progress_obj.total_watch_time_seconds if progress_obj else 0,
    }

    # Questions
    questions = LearningQuestion.objects.filter(video=video).order_by('-question_date')
    questions_data = [{
        'id': q.id,
        'user': q.user.username,
        'question': q.question,
        'answer': q.answer,
        'question_date': q.question_date.isoformat(),
        'answer_date': q.answer_date.isoformat() if q.answer_date else None,
    } for q in questions]

    # Comments (nested structure)
    comments = LearningComment.objects.filter(video=video).order_by('created_date')
    # Build tree
    comment_map = {}
    root_comments = []
    for c in comments:
        c_dict = {
            'id': c.id,
            'user': c.user.username,
            'comment': c.comment,
            'created_date': c.created_date.isoformat(),
            'replies': []
        }
        comment_map[c.id] = c_dict
        if c.parent_comment_id is None:
            root_comments.append(c_dict)
        else:
            parent = comment_map.get(c.parent_comment_id)
            if parent:
                parent['replies'].append(c_dict)

    # Ratings
    ratings_stats = LearningRating.objects.filter(video=video).aggregate(
        avg_rating=Avg('rating'),
        total_ratings=Count('id')
    )
    user_rating_obj = LearningRating.objects.filter(user=request.user, video=video).first()

    return JsonResponse({
        'id': video.id,
        'title': video.title,
        'description': video.description,
        'category_name': video.category.name,
        'video_url': video.video_url,
        'thumbnail_url': video.thumbnail_url,
        'duration_seconds': video.duration_seconds,
        'progress': progress_data,
        'questions': questions_data,
        'comments': root_comments,
        'ratings': {
            'average_rating': float(ratings_stats['avg_rating']) if ratings_stats['avg_rating'] else 0.0,
            'total_ratings': ratings_stats['total_ratings'],
            'user_rating': user_rating_obj.rating if user_rating_obj else None
        }
    })


@login_required
@require_POST
def update_progress(request):
    try:
        data = json.loads(request.body)
        video_id = data.get('video_id')
        last_position_seconds = int(data.get('last_position_seconds', 0))
        total_watch_time_increment = int(data.get('watch_time_increment', 0))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid payload'}, status=400)

    try:
        video = LearningVideo.objects.get(pk=video_id)
    except LearningVideo.DoesNotExist:
        return JsonResponse({'error': 'Video not found'}, status=404)

    # Calculate completion percentage
    completion_percentage = 0.0
    if video.duration_seconds > 0:
        completion_percentage = min(100.0, (last_position_seconds / video.duration_seconds) * 100.0)

    progress, created = LearningProgress.objects.get_or_create(
        user=request.user,
        video=video,
        defaults={
            'tenant': getattr(request.user, 'tenant', None),
            'last_position_seconds': last_position_seconds,
            'completion_percentage': Decimal(str(round(completion_percentage, 2))),
            'total_watch_time_seconds': total_watch_time_increment
        }
    )

    if not created:
        progress.last_position_seconds = last_position_seconds
        # Keep the maximum progress percentage if they rewatch
        new_pct = Decimal(str(round(completion_percentage, 2)))
        if new_pct > progress.completion_percentage:
            progress.completion_percentage = new_pct
        progress.total_watch_time_seconds += total_watch_time_increment
        progress.save()

    return JsonResponse({
        'status': 'success',
        'last_position_seconds': progress.last_position_seconds,
        'completion_percentage': float(progress.completion_percentage),
        'total_watch_time_seconds': progress.total_watch_time_seconds
    })


@login_required
@require_POST
def add_question(request):
    try:
        data = json.loads(request.body)
        video_id = data.get('video_id')
        question_text = data.get('question', '').strip()
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not question_text:
        return JsonResponse({'error': 'Question cannot be empty'}, status=400)

    try:
        video = LearningVideo.objects.get(pk=video_id)
    except LearningVideo.DoesNotExist:
        return JsonResponse({'error': 'Video not found'}, status=404)

    question = LearningQuestion.objects.create(
        tenant=getattr(request.user, 'tenant', None),
        video=video,
        user=request.user,
        question=question_text
    )

    return JsonResponse({
        'id': question.id,
        'user': question.user.username,
        'question': question.question,
        'question_date': question.question_date.isoformat(),
        'answer': None,
        'answer_date': None
    })


@login_required
@require_POST
def add_comment(request):
    try:
        data = json.loads(request.body)
        video_id = data.get('video_id')
        comment_text = data.get('comment', '').strip()
        parent_id = data.get('parent_comment_id', None)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not comment_text:
        return JsonResponse({'error': 'Comment cannot be empty'}, status=400)

    try:
        video = LearningVideo.objects.get(pk=video_id)
    except LearningVideo.DoesNotExist:
        return JsonResponse({'error': 'Video not found'}, status=404)

    parent_comment = None
    if parent_id:
        try:
            parent_comment = LearningComment.objects.get(pk=parent_id)
        except LearningComment.DoesNotExist:
            return JsonResponse({'error': 'Parent comment not found'}, status=404)

    comment = LearningComment.objects.create(
        tenant=getattr(request.user, 'tenant', None),
        video=video,
        user=request.user,
        comment=comment_text,
        parent_comment=parent_comment
    )

    return JsonResponse({
        'id': comment.id,
        'user': comment.user.username,
        'comment': comment.comment,
        'created_date': comment.created_date.isoformat(),
        'replies': []
    })


@login_required
@require_POST
def add_rating(request):
    try:
        data = json.loads(request.body)
        video_id = data.get('video_id')
        rating_val = int(data.get('rating'))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid input'}, status=400)

    if rating_val < 1 or rating_val > 5:
        return JsonResponse({'error': 'Rating must be between 1 and 5'}, status=400)

    try:
        video = LearningVideo.objects.get(pk=video_id)
    except LearningVideo.DoesNotExist:
        return JsonResponse({'error': 'Video not found'}, status=404)

    rating, created = LearningRating.objects.get_or_create(
        user=request.user,
        video=video,
        defaults={
            'tenant': getattr(request.user, 'tenant', None),
            'rating': rating_val
        }
    )

    if not created:
        rating.rating = rating_val
        rating.save()

    # Re-calculate averages
    stats = LearningRating.objects.filter(video=video).aggregate(
        avg_rating=Avg('rating'),
        total_ratings=Count('id')
    )

    return JsonResponse({
        'status': 'success',
        'average_rating': float(stats['avg_rating']) if stats['avg_rating'] else 0.0,
        'total_ratings': stats['total_ratings'],
        'user_rating': rating_val
    })


# ─── ADMIN VIEWS ─────────────────────────────────────────────────────────────

def require_admin(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return JsonResponse({'error': 'Admin privileges required'}, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper

@login_required
@require_admin
@require_GET
def admin_analytics_dashboard(request):
    # Overall dashboard stats
    total_videos = LearningVideo.objects.all().count()
    total_learners = LearningProgress.objects.values('user').distinct().count()
    
    avg_completion = LearningProgress.objects.aggregate(avg_comp=Avg('completion_percentage'))['avg_comp']
    avg_completion_pct = float(avg_completion) if avg_completion else 0.0

    total_questions = LearningQuestion.objects.all().count()
    total_comments = LearningComment.objects.all().count()
    
    avg_rating_all = LearningRating.objects.aggregate(avg_rate=Avg('rating'))['avg_rate']
    avg_rating = float(avg_rating_all) if avg_rating_all else 0.0

    # Most watched videos
    most_watched = []
    most_watched_qs = LearningVideo.objects.annotate(
        views=Count('progress_records'),
        avg_comp=Avg('progress_records__completion_percentage')
    ).order_by('-views')[:5]

    for v in most_watched_qs:
        most_watched.append({
            'title': v.title,
            'views': v.views,
            'avg_completion': float(v.avg_comp) if v.avg_comp else 0.0
        })

    # Video-by-video statistics
    video_analytics = []
    videos = LearningVideo.objects.all()
    for v in videos:
        v_stats = LearningProgress.objects.filter(video=v).aggregate(
            views=Count('id'),
            avg_comp=Avg('completion_percentage'),
            avg_time=Avg('total_watch_time_seconds')
        )
        q_count = LearningQuestion.objects.filter(video=v).count()
        c_count = LearningComment.objects.filter(video=v).count()
        r_stats = LearningRating.objects.filter(video=v).aggregate(avg_rate=Avg('rating'))

        video_analytics.append({
            'id': v.id,
            'title': v.title,
            'category_name': v.category.name,
            'active': v.active,
            'views': v_stats['views'] or 0,
            'avg_completion': float(v_stats['avg_comp']) if v_stats['avg_comp'] else 0.0,
            'avg_watch_time': int(v_stats['avg_time']) if v_stats['avg_time'] else 0,
            'questions_count': q_count,
            'comments_count': c_count,
            'avg_rating': float(r_stats['avg_rate']) if r_stats['avg_rate'] else 0.0
        })

    # User progress analytics
    user_analytics = []
    users = User.objects.filter(learningprogress__isnull=False).distinct()
    for u in users:
        u_progress = LearningProgress.objects.filter(user=u)
        progress_stats = u_progress.aggregate(
            watched_count=Count('id'),
            total_time=Sum('total_watch_time_seconds'),
            avg_comp=Avg('completion_percentage')
        )
        last_watched = u_progress.order_by('-last_watched_date').first()

        user_analytics.append({
            'username': u.username,
            'videos_watched': progress_stats['watched_count'] or 0,
            'total_watch_time': progress_stats['total_time'] or 0,
            'avg_completion': float(progress_stats['avg_comp']) if progress_stats['avg_comp'] else 0.0,
            'last_watched_date': last_watched.last_watched_date.isoformat() if last_watched else None
        })

    # Questions management listing
    unanswered_questions = LearningQuestion.objects.filter(answer__isnull=True)
    unanswered_data = [{
        'id': q.id,
        'video_title': q.video.title,
        'user': q.user.username,
        'question': q.question,
        'question_date': q.question_date.isoformat()
    } for q in unanswered_questions]

    all_questions = LearningQuestion.objects.all().order_by('-question_date')
    questions_data = [{
        'id': q.id,
        'video_title': q.video.title,
        'user': q.user.username,
        'question': q.question,
        'answer': q.answer,
        'question_date': q.question_date.isoformat(),
        'answer_date': q.answer_date.isoformat() if q.answer_date else None
    } for q in all_questions]

    return JsonResponse({
        'summary': {
            'total_videos': total_videos,
            'total_learners': total_learners,
            'avg_completion_pct': avg_completion_pct,
            'total_questions': total_questions,
            'total_comments': total_comments,
            'avg_rating': avg_rating
        },
        'most_watched': most_watched,
        'video_analytics': video_analytics,
        'user_analytics': user_analytics,
        'unanswered_questions': unanswered_data,
        'questions': questions_data
    })


@login_required
@require_admin
@require_POST
def admin_answer_question(request):
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        answer_text = data.get('answer', '').strip()
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not answer_text:
        return JsonResponse({'error': 'Answer cannot be empty'}, status=400)

    try:
        question = LearningQuestion.objects.get(pk=question_id)
    except LearningQuestion.DoesNotExist:
        return JsonResponse({'error': 'Question not found'}, status=404)

    question.answer = answer_text
    question.answer_date = timezone.now()
    question.save()

    return JsonResponse({
        'status': 'success',
        'id': question.id,
        'answer': question.answer,
        'answer_date': question.answer_date.isoformat()
    })


@login_required
@require_admin
@require_POST
def admin_manage_video(request):
    """Create, Edit or Deactivate a Video entry."""
    try:
        data = json.loads(request.body)
        action = data.get('action') # 'create' | 'edit' | 'deactivate'
        video_id = data.get('id')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    tenant = getattr(request.user, 'tenant', None)

    if action == 'deactivate':
        try:
            video = LearningVideo.objects.get(pk=video_id)
            video.active = False
            video.save()
            return JsonResponse({'status': 'success'})
        except LearningVideo.DoesNotExist:
            return JsonResponse({'error': 'Video not found'}, status=404)

    # Validate inputs
    title = data.get('title')
    description = data.get('description', '')
    category_id = data.get('category_id')
    thumbnail_url = data.get('thumbnail_url', '')
    video_url = data.get('video_url')
    duration_seconds = int(data.get('duration_seconds', 0))
    display_order = int(data.get('display_order', 0))

    if not title or not video_url or not category_id:
        return JsonResponse({'error': 'Missing required fields'}, status=400)

    try:
        category = LearningCategory.objects.get(pk=category_id)
    except LearningCategory.DoesNotExist:
        return JsonResponse({'error': 'Category not found'}, status=404)

    # Slug generation
    slug = title.lower().replace(' ', '-').replace('/', '-')

    if action == 'create':
        video = LearningVideo.objects.create(
            tenant=tenant,
            category=category,
            title=title,
            slug=slug,
            description=description,
            thumbnail_url=thumbnail_url,
            video_url=video_url,
            duration_seconds=duration_seconds,
            display_order=display_order,
            active=True
        )
        return JsonResponse({'status': 'success', 'id': video.id})

    elif action == 'edit':
        try:
            video = LearningVideo.objects.get(pk=video_id)
            video.category = category
            video.title = title
            video.slug = slug
            video.description = description
            video.thumbnail_url = thumbnail_url
            video.video_url = video_url
            video.duration_seconds = duration_seconds
            video.display_order = display_order
            video.save()
            return JsonResponse({'status': 'success', 'id': video.id})
        except LearningVideo.DoesNotExist:
            return JsonResponse({'error': 'Video not found'}, status=404)

    return JsonResponse({'error': 'Invalid action'}, status=400)
