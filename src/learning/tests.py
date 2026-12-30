from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from tenant_management.models import Tenant
from .models import LearningCategory, LearningVideo, LearningProgress, LearningQuestion, LearningComment, LearningRating
from decimal import Decimal

User = get_user_model()

class LearningHubAPITests(TestCase):
    def setUp(self):
        self.client = Client()
        # Create a tenant
        self.tenant = Tenant.objects.create(name="Test Tenant", tenant_id="test")
        
        # Create a user linked to the tenant
        self.user = User.objects.create_user(
            username="testuser",
            password="testpassword",
            email="test@test.com",
            tenant=self.tenant
        )
        
        # Authenticate
        self.client.login(username="testuser", password="testpassword")

        # Create Category
        self.category = LearningCategory.objects.create(
            tenant=self.tenant,
            name="Fried Chicken Recipes",
            description="All about chicken recipes",
            display_order=1
        )

        # Create Video
        self.video = LearningVideo.objects.create(
            tenant=self.tenant,
            category=self.category,
            title="Fried Chicken Fundamentals",
            slug="fried-chicken-fundamentals",
            description="Fundamentals of frying",
            video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4",
            duration_seconds=100,
            display_order=1
        )

    def test_get_categories_and_videos(self):
        url = reverse('learning:api_categories')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('categories', data)
        self.assertEqual(len(data['categories']), 1)
        self.assertEqual(data['categories'][0]['name'], "Fried Chicken Recipes")
        self.assertEqual(len(data['categories'][0]['videos']), 1)
        self.assertEqual(data['categories'][0]['videos'][0]['title'], "Fried Chicken Fundamentals")

    def test_get_video_details(self):
        url = reverse('learning:api_video_details', args=[self.video.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['title'], "Fried Chicken Fundamentals")
        self.assertEqual(data['duration_seconds'], 100)
        self.assertIn('progress', data)
        self.assertIn('questions', data)
        self.assertIn('comments', data)
        self.assertIn('ratings', data)

    def test_update_progress(self):
        url = reverse('learning:api_update_progress')
        payload = {
            'video_id': self.video.id,
            'last_position_seconds': 65,
            'watch_time_increment': 10
        }
        response = self.client.post(url, payload, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['last_position_seconds'], 65)
        self.assertEqual(data['completion_percentage'], 65.0)

        # Check DB
        prog = LearningProgress.objects.get(user=self.user, video=self.video)
        self.assertEqual(prog.last_position_seconds, 65)
        self.assertEqual(float(prog.completion_percentage), 65.0)

    def test_add_rating(self):
        url = reverse('learning:api_add_rating')
        payload = {
            'video_id': self.video.id,
            'rating': 5
        }
        response = self.client.post(url, payload, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['user_rating'], 5)
        self.assertEqual(data['average_rating'], 5.0)

        # Check DB
        rate = LearningRating.objects.get(user=self.user, video=self.video)
        self.assertEqual(rate.rating, 5)
