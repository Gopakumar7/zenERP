from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from learning.models import LearningCategory, LearningVideo, LearningProgress, LearningQuestion, LearningComment, LearningRating
from tenant_management.models import Tenant
from decimal import Decimal

User = get_user_model()

class Command(BaseCommand):
    help = 'Seeds sample data for the Learning Hub module'

    def handle(self, *args, **options):
        self.stdout.write('Seeding Learning Hub data...')

        # Get first user and tenant
        user = User.objects.first()
        if not user:
            self.stdout.write(self.style.ERROR('No users found. Please create a user or run initialize script first.'))
            return

        tenant = getattr(user, 'tenant', None)
        if not tenant:
            tenant = Tenant.objects.first()

        # 1. Categories
        cat_data = [
            ("Welcome to Lala Food Consultants", "Introduction to Lala Food Consultants and core values.", 1),
            ("Restaurant Setup & Operations", "Best practices for setting up kitchen workflows, staff management, and hygiene.", 2),
            ("Fried Chicken Recipes", "Mastering the crunch, spice, and frying times for Lala signature fried chicken.", 3),
            ("Alfam & Grilled Specialties", "Understanding marinades, temperature controls, and grilling setups for Alfam.", 4)
        ]

        categories = []
        for name, desc, order in cat_data:
            cat, created = LearningCategory.objects.get_or_create(
                name=name,
                defaults={
                    'tenant': tenant,
                    'description': desc,
                    'display_order': order,
                    'active': True
                }
            )
            if not created:
                cat.description = desc
                cat.display_order = order
                cat.save()
            categories.append(cat)
            self.stdout.write(f"Category '{name}' created/updated.")

        # 2. Videos (1 sample video per category using working public URLs for a smooth presentation)
        video_data = [
            (
                categories[0],
                "Introduction to Lala Food Consultants",
                "Introduction",
                "Get started with Lala Food Consultants training. Learn about our standards, brand philosophy, and overview of the training hubs.",
                "https://images.unsplash.com/photo-1552566626-52f8b828add9?auto=format&fit=crop&w=800&q=80",
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4",
                15, 1
            ),
            (
                categories[1],
                "Kitchen Layout and Hygiene Operations",
                "kitchen-layout",
                "Learn how to set up your restaurant kitchen for maximum efficiency, safety, and strict hygiene protocols.",
                "https://images.unsplash.com/photo-1556910103-1c02745aae4d?auto=format&fit=crop&w=800&q=80",
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
                15, 2
            ),
            (
                categories[2],
                "Fried Chicken Fundamentals",
                "fried-chicken-fundamentals",
                "The core techniques of brining, coating, and deep frying to achieve our signature crunch.",
                "https://images.unsplash.com/photo-1569058242253-92a9c755a0ec?auto=format&fit=crop&w=800&q=80",
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4",
                15, 3
            ),
            (
                categories[3],
                "Mastering Alfam & Grilled Specialties",
                "mastering-alfam-grilled",
                "Secrets to grilling tender meat, maintaining stable charcoal temperature, and applying seasoning coats.",
                "https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80",
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
                596, 4
            )
        ]

        videos = []
        for cat, title, slug, desc, thumb, url, dur, order in video_data:
            vid, created = LearningVideo.objects.get_or_create(
                category=cat,
                title=title,
                defaults={
                    'tenant': tenant,
                    'slug': slug,
                    'description': desc,
                    'thumbnail_url': thumb,
                    'video_url': url,
                    'duration_seconds': dur,
                    'display_order': order,
                    'active': True
                }
            )
            if not created:
                vid.description = desc
                vid.thumbnail_url = thumb
                vid.video_url = url
                vid.duration_seconds = dur
                vid.display_order = order
                vid.save()
            videos.append(vid)
            self.stdout.write(f"Video '{title}' created/updated.")

        # 3. User Progress: Fried Chicken Fundamentals watched 65%
        target_video = videos[2] # Fried Chicken Fundamentals
        progress, created = LearningProgress.objects.get_or_create(
            user=user,
            video=target_video,
            defaults={
                'tenant': tenant,
                'last_position_seconds': 9,
                'completion_percentage': Decimal('65.00'),
                'total_watch_time_seconds': 45
            }
        )
        if not created:
            progress.last_position_seconds = 9
            progress.completion_percentage = Decimal('65.00')
            progress.total_watch_time_seconds = 45
            progress.save()
        self.stdout.write(f"User progress for '{user.username}' on '{target_video.title}' created/updated.")

        # 4. Question & Admin Reply
        question, created = LearningQuestion.objects.get_or_create(
            video=target_video,
            user=user,
            question="What is the ideal temperature of oil for frying the chicken?",
            defaults={
                'tenant': tenant,
                'answer': "The ideal temperature is 170°C (340°F). If it is too hot, the skin burns before the meat cooks; too cold, and it becomes oily.",
                'answer_date': timezone.now()
            }
        )
        self.stdout.write("Sample question and admin reply created.")

        # 5. Comment
        comment, created = LearningComment.objects.get_or_create(
            video=target_video,
            user=user,
            comment="The step-by-step coating technique was extremely helpful! Made a huge difference.",
            defaults={
                'tenant': tenant
            }
        )
        self.stdout.write("Sample comment created.")

        # 6. Rating
        rating, created = LearningRating.objects.get_or_create(
            video=target_video,
            user=user,
            defaults={
                'tenant': tenant,
                'rating': 5
            }
        )
        self.stdout.write("Sample 5-star rating created.")

        self.stdout.write(self.style.SUCCESS('Seeding complete.'))
