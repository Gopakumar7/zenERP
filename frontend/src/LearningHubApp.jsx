import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  BookOpen, Play, Pause, RotateCcw, MessageSquare, HelpCircle, 
  Star, Shield, ArrowLeft, Plus, Trash2, CheckCircle2, 
  ChevronRight, Flame, Utensils, CheckCircle, 
  BarChart3, Users, Settings, Clock, Send, Reply, X, Edit, Info
} from 'lucide-react';

// CSRF helper
axios.defaults.xsrfCookieName = 'csrftoken';
axios.defaults.xsrfHeaderName = 'X-CSRFToken';

export default function LearningHubApp() {
  const currentUser = window.CURRENT_USER || { id: 1, username: 'admin', is_staff: true };

  // UI Views: 'home' | 'category' | 'video' | 'admin'
  const [currentView, setCurrentView] = useState('home');
  const [selectedCategory, setSelectedCategory] = useState(null);
  const [selectedVideoId, setSelectedVideoId] = useState(null);
  const [activeAdminTab, setActiveAdminTab] = useState('analytics'); // 'analytics' | 'videos' | 'questions'

  // Data State
  const [loading, setLoading] = useState(true);
  const [categories, setCategories] = useState([]);
  const [continueWatching, setContinueWatching] = useState([]);
  const [popularVideos, setPopularVideos] = useState([]);
  const [recentlyAdded, setRecentlyAdded] = useState([]);
  const [videoDetails, setVideoDetails] = useState(null);

  // Admin Data
  const [adminAnalytics, setAdminAnalytics] = useState(null);
  const [adminVideoForm, setAdminVideoForm] = useState({
    id: null,
    title: '',
    description: '',
    category_id: '',
    thumbnail_url: '',
    video_url: '',
    duration_seconds: 60,
    display_order: 1
  });
  const [showVideoFormModal, setShowVideoFormModal] = useState(false);
  const [answeringQuestionId, setAnsweringQuestionId] = useState(null);
  const [adminAnswerText, setAdminAnswerText] = useState('');

  // Interactions State
  const [questionText, setQuestionText] = useState('');
  const [commentText, setCommentText] = useState('');
  const [replyText, setReplyText] = useState('');
  const [replyParentId, setReplyParentId] = useState(null);
  const [userRating, setUserRating] = useState(0);

  // Toast Notification
  const [toasts, setToasts] = useState([]);

  // Video Ref for seeking/progress
  const videoRef = useRef(null);
  const [lastSavedPosition, setLastSavedPosition] = useState(0);
  const [watchTimeIncrement, setWatchTimeIncrement] = useState(0);
  const progressTimerRef = useRef(null);

  const showToast = (type, title, message = '') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, type, title, message }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4000);
  };

  // Fetch initial data
  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await axios.get('/learning/api/categories/');
      setCategories(res.data.categories || []);
      setContinueWatching(res.data.continue_watching || []);
      setPopularVideos(res.data.popular_videos || []);
      setRecentlyAdded(res.data.recently_added || []);
      
      // Auto-check URL parameters for categories
      const params = new URLSearchParams(window.location.search);
      const catParam = params.get('category');
      if (catParam) {
        let catObj = null;
        if (catParam === 'setup') {
          catObj = res.data.categories.find(c => c.name.includes('Setup'));
        } else if (catParam === 'chicken') {
          catObj = res.data.categories.find(c => c.name.includes('Chicken'));
        } else if (catParam === 'grilled') {
          catObj = res.data.categories.find(c => c.name.includes('Alfam') || c.name.includes('Grilled'));
        }
        if (catObj) {
          setSelectedCategory(catObj);
          setCurrentView('category');
        }
      }
    } catch (err) {
      console.error(err);
      showToast('error', 'Error Loading Data', 'Failed to retrieve categories.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Poll watch progress periodically (every 5 seconds)
  useEffect(() => {
    if (currentView === 'video' && videoDetails) {
      progressTimerRef.current = setInterval(() => {
        if (videoRef.current && !videoRef.current.paused) {
          saveWatchProgress();
        }
      }, 5000);
    } else {
      if (progressTimerRef.current) {
        clearInterval(progressTimerRef.current);
      }
    }
    return () => {
      if (progressTimerRef.current) {
        clearInterval(progressTimerRef.current);
      }
    };
  }, [currentView, videoDetails, watchTimeIncrement]);

  // Load video details
  const loadVideo = async (videoId) => {
    setLoading(true);
    try {
      const res = await axios.get(`/learning/api/videos/${videoId}/`);
      setVideoDetails(res.data);
      setUserRating(res.data.ratings.user_rating || 0);
      setLastSavedPosition(res.data.progress.last_position_seconds || 0);
      setWatchTimeIncrement(0);
      setSelectedVideoId(videoId);
      setCurrentView('video');
    } catch (err) {
      console.error(err);
      showToast('error', 'Error loading video', 'Unable to retrieve video information.');
    } finally {
      setLoading(false);
    }
  };

  // Save Progress API
  const saveWatchProgress = async (completed = false) => {
    if (!videoRef.current || !videoDetails) return;
    const currentPos = Math.floor(videoRef.current.currentTime);
    const duration = videoDetails.duration_seconds || Math.floor(videoRef.current.duration) || 1;
    
    // Calculate increment
    const increment = watchTimeIncrement + 5; 
    setWatchTimeIncrement(0); // reset tracking

    try {
      const res = await axios.post('/learning/api/progress/update/', {
        video_id: videoDetails.id,
        last_position_seconds: completed ? duration : currentPos,
        watch_time_increment: increment
      });
      // update state completion percentage
      setVideoDetails(prev => ({
        ...prev,
        progress: {
          ...prev.progress,
          last_position_seconds: res.data.last_position_seconds,
          completion_percentage: res.data.completion_percentage
        }
      }));
    } catch (err) {
      console.warn("Failed to update progress", err);
    }
  };

  const resumeVideo = () => {
    if (videoRef.current && videoDetails) {
      videoRef.current.currentTime = lastSavedPosition;
      videoRef.current.play();
      showToast('info', 'Resumed Video', `Jumped to position: ${formatTime(lastSavedPosition)}`);
    }
  };

  // Submit Question API
  const handleAskQuestion = async (e) => {
    e.preventDefault();
    if (!questionText.trim()) return;
    try {
      const res = await axios.post('/learning/api/questions/', {
        video_id: videoDetails.id,
        question: questionText
      });
      setVideoDetails(prev => ({
        ...prev,
        questions: [res.data, ...prev.questions]
      }));
      setQuestionText('');
      showToast('success', 'Question Submitted', 'Our training admins will respond shortly.');
    } catch (err) {
      showToast('error', 'Submission Failed', 'Failed to submit question.');
    }
  };

  // Submit Comment API
  const handleAddComment = async (e, parentId = null) => {
    e.preventDefault();
    const commentContent = parentId ? replyText : commentText;
    if (!commentContent.trim()) return;

    try {
      const res = await axios.post('/learning/api/comments/', {
        video_id: videoDetails.id,
        comment: commentContent,
        parent_comment_id: parentId
      });

      if (parentId) {
        // Append reply inside nested list
        setVideoDetails(prev => {
          const updatedComments = prev.comments.map(c => {
            if (c.id === parentId) {
              return { ...c, replies: [...c.replies, res.data] };
            }
            return c;
          });
          return { ...prev, comments: updatedComments };
        });
        setReplyText('');
        setReplyParentId(null);
      } else {
        setVideoDetails(prev => ({
          ...prev,
          comments: [...prev.comments, res.data]
        }));
        setCommentText('');
      }
      showToast('success', 'Comment Posted');
    } catch (err) {
      showToast('error', 'Error posting comment');
    }
  };

  // Submit Rating API
  const handleRateVideo = async (rating) => {
    try {
      const res = await axios.post('/learning/api/ratings/', {
        video_id: videoDetails.id,
        rating: rating
      });
      setUserRating(res.data.user_rating);
      setVideoDetails(prev => ({
        ...prev,
        ratings: {
          ...prev.ratings,
          average_rating: res.data.average_rating,
          total_ratings: res.data.total_ratings,
          user_rating: res.data.user_rating
        }
      }));
      showToast('success', 'Video Rated', `You gave it ${rating} stars!`);
    } catch (err) {
      showToast('error', 'Rating Failed');
    }
  };

  // Load Admin Analytics & Dashboard
  const loadAdminDashboard = async () => {
    setLoading(true);
    try {
      const res = await axios.get('/learning/api/admin/analytics/');
      setAdminAnalytics(res.data);
      setCurrentView('admin');
    } catch (err) {
      showToast('error', 'Admin Access Denied', 'Unable to fetch admin dashboard details.');
    } finally {
      setLoading(false);
    }
  };

  // Submit Admin Answer Question
  const handleAdminAnswer = async (questionId) => {
    if (!adminAnswerText.trim()) return;
    try {
      await axios.post('/learning/api/admin/questions/answer/', {
        question_id: questionId,
        answer: adminAnswerText
      });
      showToast('success', 'Question Answered');
      setAdminAnswerText('');
      setAnsweringQuestionId(null);
      // Reload admin analytics
      loadAdminDashboard();
    } catch (err) {
      showToast('error', 'Answering Failed');
    }
  };

  // Admin Video Actions: Create/Edit
  const handleSaveVideo = async (e) => {
    e.preventDefault();
    try {
      const action = adminVideoForm.id ? 'edit' : 'create';
      const payload = {
        action: action,
        id: adminVideoForm.id,
        title: adminVideoForm.title,
        description: adminVideoForm.description,
        category_id: adminVideoForm.category_id,
        thumbnail_url: adminVideoForm.thumbnail_url,
        video_url: adminVideoForm.video_url,
        duration_seconds: parseInt(adminVideoForm.duration_seconds),
        display_order: parseInt(adminVideoForm.display_order)
      };

      await axios.post('/learning/api/admin/videos/', payload);
      showToast('success', `Video ${action === 'edit' ? 'Updated' : 'Created'}`);
      setShowVideoFormModal(false);
      // Reset form
      setAdminVideoForm({
        id: null,
        title: '',
        description: '',
        category_id: '',
        thumbnail_url: '',
        video_url: '',
        duration_seconds: 60,
        display_order: 1
      });
      loadAdminDashboard();
    } catch (err) {
      showToast('error', 'Save Failed', err.response?.data?.error || 'Check fields.');
    }
  };

  // Admin Deactivate Video
  const handleDeactivateVideo = async (videoId) => {
    if (!confirm('Are you sure you want to deactivate this video?')) return;
    try {
      await axios.post('/learning/api/admin/videos/', {
        action: 'deactivate',
        id: videoId
      });
      showToast('success', 'Video Deactivated');
      loadAdminDashboard();
    } catch (err) {
      showToast('error', 'Failed to deactivate video');
    }
  };

  // Navigation handlers
  const handleCategoryClick = (cat) => {
    setSelectedCategory(cat);
    setCurrentView('category');
  };

  const handleBackToHome = () => {
    fetchData();
    setCurrentView('home');
  };

  const formatTime = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 pb-12">
      {/* Toast Notification */}
      <div className="fixed top-6 right-6 z-[99999] flex flex-col gap-3 pointer-events-none" style={{ minWidth: '320px' }}>
        {toasts.map(t => (
          <div
            key={t.id}
            className={`flex items-start gap-3 px-5 py-4 rounded-2xl shadow-2xl border backdrop-blur-sm animate-in fade-in slide-in-from-right-8 duration-300 pointer-events-auto ${
              t.type === 'success'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : t.type === 'error'
                ? 'bg-rose-50 border-rose-200 text-rose-800'
                : 'bg-indigo-50 border-indigo-200 text-indigo-800'
            }`}
          >
            <span className="text-lg mt-0.5">
              {t.type === 'success' ? '✓' : t.type === 'error' ? '✕' : 'ℹ'}
            </span>
            <div className="flex-1">
              <p className="font-bold text-sm">{t.title}</p>
              {t.message && <p className="text-xs mt-0.5 opacity-75">{t.message}</p>}
            </div>
          </div>
        ))}
      </div>

      {/* Main Header Options */}
      <div className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-sm px-6 py-4 flex justify-between items-center">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white font-bold shadow-md">
            <BookOpen className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold text-slate-900 tracking-tight">Learning Hub</h1>
            <p className="text-slate-500 text-xs font-semibold">Video Knowledge & Training Academy</p>
          </div>
        </div>

        <div className="flex gap-3">
          {currentUser.is_staff && (
            <button 
              onClick={currentView === 'admin' ? handleBackToHome : loadAdminDashboard} 
              className="flex items-center gap-2 px-4 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-xl text-xs font-bold transition-all shadow-sm"
            >
              {currentView === 'admin' ? (
                <>
                  <ArrowLeft className="w-4 h-4" /> Exit Admin
                </>
              ) : (
                <>
                  <Shield className="w-4 h-4" /> Admin Console
                </>
              )}
            </button>
          )}
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 mt-8">
        {loading ? (
          <div className="flex flex-col justify-center items-center py-24 gap-4">
            <div className="w-12 h-12 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin"></div>
            <p className="text-sm font-semibold text-slate-500">Loading contents...</p>
          </div>
        ) : (
          <>
            {/* ─── HOME VIEW ────────────────────────────────────────────────── */}
            {currentView === 'home' && (
              <div className="space-y-10">
                {/* Continue Watching Section */}
                {continueWatching.length > 0 && (
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
                      <Clock className="w-5 h-5 text-indigo-600" /> Continue Watching
                    </h2>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                      {continueWatching.map(item => (
                        <div key={item.id} className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col justify-between hover:shadow-md transition-all">
                          <div className="p-5 flex gap-4">
                            <img 
                              src={item.thumbnail_url || 'https://images.unsplash.com/photo-1552566626-52f8b828add9?auto=format&fit=crop&w=400&q=80'} 
                              alt={item.title} 
                              className="w-20 h-20 rounded-xl object-cover border border-slate-100 flex-shrink-0"
                            />
                            <div className="min-w-0">
                              <span className="text-[10px] uppercase tracking-wider font-bold text-indigo-600">{item.category_name}</span>
                              <h3 className="font-extrabold text-sm text-slate-900 truncate mt-1">{item.title}</h3>
                              <p className="text-slate-500 text-xs mt-1">Duration: {formatTime(item.duration_seconds)}</p>
                              
                              <div className="flex items-center gap-2 mt-2">
                                <div className="flex-1 bg-slate-100 h-1.5 rounded-full overflow-hidden">
                                  <div className="bg-emerald-500 h-full rounded-full" style={{ width: `${item.progress.completion_percentage}%` }}></div>
                                </div>
                                <span className="text-[10px] font-bold text-slate-700">{item.progress.completion_percentage}%</span>
                              </div>
                            </div>
                          </div>
                          
                          <div className="px-5 py-3.5 bg-slate-50/50 border-t border-slate-100 flex justify-end">
                            <button 
                              onClick={() => loadVideo(item.id)} 
                              className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-bold transition-colors shadow-sm"
                            >
                              Resume Watching
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Popular & Recent Row */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                  {/* Popular Videos */}
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
                      <Flame className="w-5 h-5 text-amber-500 animate-pulse" /> Popular Videos
                    </h2>
                    <div className="bg-white rounded-2xl border border-slate-200 p-5 divide-y divide-slate-100">
                      {popularVideos.map((vid, idx) => (
                        <div 
                          key={vid.id} 
                          onClick={() => loadVideo(vid.id)}
                          className="flex items-center gap-4 py-3.5 first:pt-0 last:pb-0 cursor-pointer group hover:bg-slate-50/50 rounded-xl px-2 -mx-2 transition-all"
                        >
                          <div className="w-6 h-6 rounded-full bg-slate-100 flex items-center justify-center font-bold text-xs text-slate-500">
                            {idx + 1}
                          </div>
                          <img src={vid.thumbnail_url} className="w-12 h-12 rounded-lg object-cover flex-shrink-0" />
                          <div className="flex-1 min-w-0">
                            <h3 className="font-extrabold text-sm text-slate-900 truncate group-hover:text-indigo-600 transition-colors">{vid.title}</h3>
                            <div className="flex items-center gap-3 text-slate-500 text-xs mt-0.5">
                              <span>{vid.category_name}</span>
                              <span>•</span>
                              <span>{formatTime(vid.duration_seconds)}</span>
                            </div>
                          </div>
                          <div className="flex items-center gap-1 text-amber-500 font-bold text-sm">
                            <Star className="w-4 h-4 fill-current" />
                            {vid.avg_rating.toFixed(1)}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Recently Added */}
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
                      <Plus className="w-5 h-5 text-emerald-500" /> Recently Added
                    </h2>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      {recentlyAdded.map(vid => (
                        <div 
                          key={vid.id}
                          onClick={() => loadVideo(vid.id)}
                          className="bg-white rounded-2xl border border-slate-200 overflow-hidden cursor-pointer hover:shadow-md hover:border-indigo-200 transition-all group"
                        >
                          <div className="aspect-video w-full overflow-hidden relative bg-slate-900">
                            <img src={vid.thumbnail_url} className="w-full h-full object-cover group-hover:scale-105 transition-transform" />
                            <div className="absolute bottom-2 right-2 bg-slate-900/80 backdrop-blur-sm text-white px-2 py-0.5 rounded text-[10px] font-bold">
                              {formatTime(vid.duration_seconds)}
                            </div>
                          </div>
                          <div className="p-4">
                            <span className="text-[10px] uppercase font-bold text-indigo-600">{vid.category_name}</span>
                            <h3 className="font-extrabold text-sm text-slate-950 truncate mt-1">{vid.title}</h3>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Categories Section */}
                <div>
                  <h2 className="text-lg font-bold text-slate-900 mb-4">Training Categories</h2>
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                    {categories.map(cat => {
                      // pick icon based on order or name
                      let Icon = Utensils;
                      if (cat.name.includes('Welcome')) Icon = BookOpen;
                      else if (cat.name.includes('Chicken')) Icon = Flame;
                      else if (cat.name.includes('Grilled') || cat.name.includes('Alfam')) Icon = Flame;

                      return (
                        <div 
                          key={cat.id} 
                          onClick={() => handleCategoryClick(cat)}
                          className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm hover:shadow-md hover:border-indigo-500 cursor-pointer transition-all flex flex-col justify-between h-48 group"
                        >
                          <div className="flex justify-between items-start">
                            <div className="p-3 bg-indigo-50 text-indigo-600 rounded-2xl group-hover:bg-indigo-600 group-hover:text-white transition-all">
                              <Icon className="w-6 h-6" />
                            </div>
                            <span className="text-xs font-bold bg-slate-100 text-slate-600 px-2.5 py-1 rounded-full">
                              {cat.videos.length} Videos
                            </span>
                          </div>
                          
                          <div>
                            <h3 className="font-extrabold text-base text-slate-900 group-hover:text-indigo-600 transition-all">{cat.name}</h3>
                            <p className="text-slate-500 text-xs mt-1.5 line-clamp-2">{cat.description}</p>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {/* ─── CATEGORY VIEW ────────────────────────────────────────────── */}
            {currentView === 'category' && selectedCategory && (
              <div>
                <div className="flex items-center gap-4 mb-6">
                  <button onClick={handleBackToHome} className="p-2 hover:bg-slate-100 rounded-xl transition-all">
                    <ArrowLeft className="w-5 h-5 text-slate-600" />
                  </button>
                  <div>
                    <h2 className="text-2xl font-black text-slate-900">{selectedCategory.name}</h2>
                    <p className="text-slate-500 text-sm">{selectedCategory.description}</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  {selectedCategory.videos.map(vid => (
                    <div 
                      key={vid.id}
                      onClick={() => loadVideo(vid.id)}
                      className="bg-white border border-slate-200 rounded-3xl overflow-hidden shadow-sm hover:shadow-md hover:border-indigo-400 cursor-pointer transition-all group"
                    >
                      <div className="aspect-video w-full bg-slate-900 overflow-hidden relative">
                        <img src={vid.thumbnail_url} className="w-full h-full object-cover group-hover:scale-105 transition-transform" />
                        <div className="absolute bottom-3 right-3 bg-slate-900/80 backdrop-blur-sm text-white px-2.5 py-1 rounded-md text-xs font-bold">
                          {formatTime(vid.duration_seconds)}
                        </div>
                      </div>

                      <div className="p-5 flex flex-col justify-between h-44">
                        <div>
                          <h3 className="font-extrabold text-base text-slate-900 group-hover:text-indigo-600 transition-colors line-clamp-1">{vid.title}</h3>
                          <p className="text-slate-500 text-xs mt-2 line-clamp-2">{vid.description}</p>
                        </div>

                        {/* Progress */}
                        <div className="flex items-center gap-3 border-t border-slate-50 pt-4">
                          <div className="flex-1 bg-slate-100 h-2 rounded-full overflow-hidden">
                            <div className="bg-emerald-500 h-full rounded-full" style={{ width: `${vid.progress.completion_percentage}%` }}></div>
                          </div>
                          <span className="text-[11px] font-bold text-slate-600">{vid.progress.completion_percentage.toFixed(0)}% Completed</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* ─── VIDEO PLAYER VIEW ────────────────────────────────────────── */}
            {currentView === 'video' && videoDetails && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                {/* Main Video Content */}
                <div className="lg:col-span-2 space-y-6">
                  <div className="flex items-center gap-3">
                    <button onClick={handleBackToHome} className="p-2 hover:bg-slate-100 rounded-xl transition-all">
                      <ArrowLeft className="w-5 h-5 text-slate-600" />
                    </button>
                    <div>
                      <span className="text-xs font-extrabold uppercase text-indigo-600">{videoDetails.category_name}</span>
                      <h2 className="text-xl font-extrabold text-slate-950">{videoDetails.title}</h2>
                    </div>
                  </div>

                  {/* HTML5 video player */}
                  <div className="aspect-video w-full rounded-3xl bg-black overflow-hidden relative shadow-lg group">
                    <video 
                      ref={videoRef}
                      src={videoDetails.video_url} 
                      controls
                      className="w-full h-full"
                      onPlay={() => setWatchTimeIncrement(0)}
                      onPause={() => saveWatchProgress(false)}
                      onEnded={() => saveWatchProgress(true)}
                    />
                  </div>

                  {/* Description Box */}
                  <div className="bg-white rounded-3xl p-6 border border-slate-200 shadow-sm space-y-4">
                    <div className="flex justify-between items-center flex-wrap gap-4 border-b border-slate-100 pb-4">
                      <div>
                        <p className="text-xs text-slate-400 font-semibold">Video Details</p>
                        <p className="text-slate-700 text-sm font-semibold mt-1">Duration: {formatTime(videoDetails.duration_seconds)}</p>
                      </div>
                      
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <p className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Completion Status</p>
                          <p className="text-slate-900 font-extrabold text-sm">{videoDetails.progress.completion_percentage.toFixed(0)}% Completed</p>
                        </div>
                        {lastSavedPosition > 0 && (
                          <button 
                            onClick={resumeVideo} 
                            className="flex items-center gap-1.5 px-4.5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-extrabold transition-all shadow-md shadow-indigo-100"
                          >
                            <Play className="w-3.5 h-3.5 fill-current" /> Resume Watching ({formatTime(lastSavedPosition)})
                          </button>
                        )}
                      </div>
                    </div>

                    <div>
                      <h3 className="font-bold text-slate-900 text-sm">Description</h3>
                      <p className="text-slate-500 text-xs leading-relaxed mt-1">{videoDetails.description}</p>
                    </div>
                  </div>

                  {/* Ratings */}
                  <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm flex items-center justify-between">
                    <div>
                      <h3 className="font-bold text-slate-900 text-sm">Rate this Training Video</h3>
                      <p className="text-slate-500 text-xs mt-0.5">Help us optimize training delivery by ranking content.</p>
                      <div className="flex gap-1.5 mt-2.5">
                        {[1, 2, 3, 4, 5].map(star => (
                          <Star 
                            key={star}
                            onClick={() => handleRateVideo(star)}
                            className={`w-6 h-6 cursor-pointer transition-all ${
                              star <= userRating 
                                ? 'text-amber-500 fill-amber-500 hover:scale-110' 
                                : 'text-slate-300 hover:text-amber-400'
                            }`}
                          />
                        ))}
                      </div>
                    </div>

                    <div className="text-right bg-slate-50 rounded-2xl p-4 border border-slate-100 min-w-[150px] flex flex-col items-center">
                      <span className="text-2xl font-black text-slate-900">{videoDetails.ratings.average_rating.toFixed(1)}</span>
                      <div className="flex gap-0.5 text-amber-500 mt-1">
                        {[1, 2, 3, 4, 5].map(star => (
                          <Star 
                            key={star} 
                            className={`w-3.5 h-3.5 fill-current ${
                              star <= Math.round(videoDetails.ratings.average_rating) ? 'text-amber-500' : 'text-slate-200'
                            }`} 
                          />
                        ))}
                      </div>
                      <span className="text-[10px] font-bold text-slate-400 mt-1.5">{videoDetails.ratings.total_ratings} ratings</span>
                    </div>
                  </div>

                  {/* Questions Section */}
                  <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-6">
                    <h3 className="font-bold text-slate-900 text-base flex items-center gap-2">
                      <HelpCircle className="w-5 h-5 text-indigo-600" /> Ask a Question
                    </h3>

                    <form onSubmit={handleAskQuestion} className="flex gap-2">
                      <textarea 
                        rows="1"
                        value={questionText}
                        onChange={e => setQuestionText(e.target.value)}
                        placeholder="Ask a question about this training recipe or setup..."
                        className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500 text-xs transition-all resize-none"
                      />
                      <button type="submit" className="p-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl transition-all self-end shadow-md">
                        <Send className="w-4 h-4" />
                      </button>
                    </form>

                    <div className="space-y-4 mt-4 max-h-[400px] overflow-y-auto pr-2">
                      {videoDetails.questions.length === 0 ? (
                        <p className="text-slate-400 text-xs italic text-center py-6">No questions asked yet.</p>
                      ) : (
                        videoDetails.questions.map(q => (
                          <div key={q.id} className="bg-slate-50 rounded-2xl p-4 border border-slate-100">
                            <div className="flex justify-between items-start">
                              <span className="text-xs font-bold text-slate-800">{q.user}</span>
                              <span className="text-[10px] text-slate-400 font-semibold">{new Date(q.question_date).toLocaleDateString()}</span>
                            </div>
                            <p className="text-slate-600 text-xs mt-1">{q.question}</p>

                            {q.answer ? (
                              <div className="mt-3.5 pl-3 border-l-2 border-indigo-600 bg-white/60 p-3 rounded-r-xl">
                                <p className="text-[10px] text-indigo-700 font-bold uppercase tracking-wider">Admin Reply</p>
                                <p className="text-slate-700 text-xs mt-1">{q.answer}</p>
                              </div>
                            ) : (
                              <div className="mt-2 text-[10px] text-amber-600 font-semibold italic flex items-center gap-1.5">
                                <Info className="w-3.5 h-3.5" /> Pending response from Operations Admin.
                              </div>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                {/* Sidebar - Comments & Discussion */}
                <div className="lg:col-span-1 space-y-6">
                  <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm flex flex-col" style={{ minHeight: '500px' }}>
                    <h3 className="font-bold text-slate-900 text-base flex items-center gap-2 border-b border-slate-100 pb-4">
                      <MessageSquare className="w-5 h-5 text-indigo-600" /> Discussion
                    </h3>

                    {/* Comments thread */}
                    <div className="flex-1 overflow-y-auto my-4 space-y-4 max-h-[550px] pr-2">
                      {videoDetails.comments.length === 0 ? (
                        <p className="text-slate-400 text-xs italic text-center py-12">No discussions yet. Share your thoughts!</p>
                      ) : (
                        videoDetails.comments.map(c => (
                          <div key={c.id} className="space-y-3">
                            <div className="bg-slate-50 rounded-2xl p-4 border border-slate-100">
                              <div className="flex justify-between items-center">
                                <span className="text-xs font-bold text-slate-900">{c.user}</span>
                                <span className="text-[9px] text-slate-400 font-semibold">{new Date(c.created_date).toLocaleDateString()}</span>
                              </div>
                              <p className="text-slate-700 text-xs mt-1.5">{c.comment}</p>
                              
                              <button 
                                onClick={() => {
                                  setReplyParentId(c.id);
                                  setReplyText('');
                                }} 
                                className="text-[10px] text-indigo-600 hover:text-indigo-700 font-bold mt-2.5 flex items-center gap-1"
                              >
                                <Reply className="w-3 h-3" /> Reply
                              </button>
                            </div>

                            {/* Replies */}
                            {c.replies && c.replies.map(reply => (
                              <div key={reply.id} className="ml-6 bg-indigo-50/20 border-l border-indigo-100 rounded-r-2xl p-3.5">
                                <div className="flex justify-between items-center">
                                  <span className="text-[11px] font-bold text-slate-900">{reply.user}</span>
                                  <span className="text-[9px] text-slate-400 font-semibold">{new Date(reply.created_date).toLocaleDateString()}</span>
                                </div>
                                <p className="text-slate-700 text-xs mt-1.5">{reply.comment}</p>
                              </div>
                            ))}

                            {/* Reply Input Form */}
                            {replyParentId === c.id && (
                              <form onSubmit={(e) => handleAddComment(e, c.id)} className="ml-6 flex gap-1.5 items-center">
                                <input 
                                  type="text" 
                                  value={replyText}
                                  onChange={e => setReplyText(e.target.value)}
                                  placeholder="Write a reply..."
                                  className="flex-1 bg-slate-100 border border-slate-200 rounded-xl px-3 py-1.5 focus:outline-none focus:ring-1 focus:ring-indigo-500 text-xs"
                                />
                                <button type="submit" className="p-2 bg-indigo-600 text-white rounded-lg shadow-sm">
                                  <Send className="w-3.5 h-3.5" />
                                </button>
                                <button onClick={() => setReplyParentId(null)} className="p-2 bg-slate-200 text-slate-500 rounded-lg">
                                  <X className="w-3.5 h-3.5" />
                                </button>
                              </form>
                            )}
                          </div>
                        ))
                      )}
                    </div>

                    {/* Post Comment */}
                    <form onSubmit={(e) => handleAddComment(e)} className="flex gap-2 border-t border-slate-100 pt-4 mt-auto">
                      <input 
                        type="text" 
                        value={commentText}
                        onChange={e => setCommentText(e.target.value)}
                        placeholder="Add to the discussion..."
                        className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500 text-xs"
                      />
                      <button type="submit" className="p-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl shadow-md">
                        <Send className="w-4 h-4" />
                      </button>
                    </form>
                  </div>
                </div>
              </div>
            )}

            {/* ─── ADMIN CONSOLE VIEW ───────────────────────────────────────── */}
            {currentView === 'admin' && adminAnalytics && (
              <div className="space-y-8">
                {/* Admin Page Header */}
                <div className="flex items-center justify-between border-b border-slate-200 pb-4">
                  <div>
                    <h2 className="text-2xl font-black text-slate-900">Admin Console</h2>
                    <p className="text-slate-500 text-sm">Engagement, comments, questions, and video records management</p>
                  </div>
                  
                  {/* Tabs */}
                  <div className="flex gap-2.5 p-1 bg-slate-200/60 rounded-2xl border border-slate-100">
                    <button 
                      onClick={() => setActiveAdminTab('analytics')}
                      className={`px-4 py-2 text-xs font-bold rounded-xl transition-all ${activeAdminTab === 'analytics' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:bg-white/40'}`}
                    >
                      <BarChart3 className="w-3.5 h-3.5 inline mr-1" /> Analytics
                    </button>
                    <button 
                      onClick={() => setActiveAdminTab('videos')}
                      className={`px-4 py-2 text-xs font-bold rounded-xl transition-all ${activeAdminTab === 'videos' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:bg-white/40'}`}
                    >
                      <Play className="w-3.5 h-3.5 inline mr-1" /> Videos
                    </button>
                    <button 
                      onClick={() => setActiveAdminTab('questions')}
                      className={`px-4 py-2 text-xs font-bold rounded-xl transition-all ${activeAdminTab === 'questions' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:bg-white/40'}`}
                    >
                      <HelpCircle className="w-3.5 h-3.5 inline mr-1" /> Questions ({adminAnalytics.unanswered_questions.length})
                    </button>
                  </div>
                </div>

                {/* ─── TAB: ANALYTICS ───────────────────────────────────────── */}
                {activeAdminTab === 'analytics' && (
                  <div className="space-y-8 animate-in fade-in duration-300">
                    {/* Metrics Grid */}
                    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-6">
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Videos</span>
                        <span className="text-2xl font-black text-slate-900 mt-2">{adminAnalytics.summary.total_videos}</span>
                      </div>
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Learners</span>
                        <span className="text-2xl font-black text-slate-900 mt-2">{adminAnalytics.summary.total_learners}</span>
                      </div>
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Avg Completion %</span>
                        <span className="text-2xl font-black text-slate-900 mt-2">{adminAnalytics.summary.avg_completion_pct.toFixed(1)}%</span>
                      </div>
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Questions</span>
                        <span className="text-2xl font-black text-slate-900 mt-2">{adminAnalytics.summary.total_questions}</span>
                      </div>
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Comments</span>
                        <span className="text-2xl font-black text-slate-900 mt-2">{adminAnalytics.summary.total_comments}</span>
                      </div>
                      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Average Rating</span>
                        <span className="text-2xl font-black text-amber-500 mt-2 flex items-center gap-1">
                          <Star className="w-5 h-5 fill-current" />
                          {adminAnalytics.summary.avg_rating.toFixed(1)}
                        </span>
                      </div>
                    </div>

                    {/* Detailed Video Analytics */}
                    <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm">
                      <h3 className="text-base font-bold text-slate-900 mb-4 flex items-center gap-2">
                        <Play className="w-5 h-5 text-indigo-600" /> Video Analytics Summary
                      </h3>
                      
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs border-collapse">
                          <thead>
                            <tr className="border-b border-slate-100 bg-slate-50 text-slate-500 uppercase font-bold">
                              <th className="p-3">Video Title</th>
                              <th className="p-3">Category</th>
                              <th className="p-3 text-center">Views</th>
                              <th className="p-3 text-center">Avg Comp %</th>
                              <th className="p-3 text-center">Avg Watch Time</th>
                              <th className="p-3 text-center">Questions</th>
                              <th className="p-3 text-center">Comments</th>
                              <th className="p-3 text-center">Avg Rating</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {adminAnalytics.video_analytics.map(v => (
                              <tr key={v.id} className="hover:bg-slate-50/50">
                                <td className="p-3 font-bold text-slate-800">{v.title}</td>
                                <td className="p-3 text-slate-500">{v.category_name}</td>
                                <td className="p-3 text-center font-semibold text-slate-700">{v.views}</td>
                                <td className="p-3 text-center">
                                  <div className="flex items-center gap-1.5 justify-center">
                                    <div className="w-12 bg-slate-100 h-1.5 rounded-full overflow-hidden">
                                      <div className="bg-emerald-500 h-full" style={{ width: `${v.avg_completion}%` }}></div>
                                    </div>
                                    <span className="font-semibold text-slate-700">{v.avg_completion.toFixed(0)}%</span>
                                  </div>
                                </td>
                                <td className="p-3 text-center text-slate-500">{formatTime(v.avg_watch_time)}</td>
                                <td className="p-3 text-center text-slate-500">{v.questions_count}</td>
                                <td className="p-3 text-center text-slate-500">{v.comments_count}</td>
                                <td className="p-3 text-center">
                                  <span className="font-bold text-amber-500">{v.avg_rating > 0 ? v.avg_rating.toFixed(1) : '-'}</span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    {/* Learner Performance */}
                    <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm">
                      <h3 className="text-base font-bold text-slate-900 mb-4 flex items-center gap-2">
                        <Users className="w-5 h-5 text-indigo-600" /> User Analytics Summary
                      </h3>

                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs border-collapse">
                          <thead>
                            <tr className="border-b border-slate-100 bg-slate-50 text-slate-500 uppercase font-bold">
                              <th className="p-3">User</th>
                              <th className="p-3 text-center">Videos Watched</th>
                              <th className="p-3 text-center">Total Watch Time</th>
                              <th className="p-3 text-center">Avg Completion</th>
                              <th className="p-3 text-center">Last Active</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {adminAnalytics.user_analytics.map(u => (
                              <tr key={u.username} className="hover:bg-slate-50/50">
                                <td className="p-3 font-bold text-slate-800">{u.username}</td>
                                <td className="p-3 text-center text-slate-600 font-semibold">{u.videos_watched}</td>
                                <td className="p-3 text-center text-slate-500">{formatTime(u.total_watch_time)}</td>
                                <td className="p-3 text-center font-bold text-slate-700">{u.avg_completion.toFixed(0)}%</td>
                                <td className="p-3 text-center text-slate-400">{u.last_watched_date ? new Date(u.last_watched_date).toLocaleString() : 'Never'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* ─── TAB: VIDEOS CRUD ─────────────────────────────────────── */}
                {activeAdminTab === 'videos' && (
                  <div className="space-y-6 animate-in fade-in duration-300">
                    <div className="flex justify-between items-center">
                      <h3 className="text-base font-bold text-slate-900">Manage Videos Database</h3>
                      <button 
                        onClick={() => {
                          setAdminVideoForm({
                            id: null,
                            title: '',
                            description: '',
                            category_id: categories[0]?.id || '',
                            thumbnail_url: '',
                            video_url: '',
                            duration_seconds: 60,
                            display_order: 1
                          });
                          setShowVideoFormModal(true);
                        }}
                        className="flex items-center gap-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md shadow-indigo-100 transition-all"
                      >
                        <Plus className="w-4 h-4" /> Add Video record
                      </button>
                    </div>

                    <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm">
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs border-collapse">
                          <thead>
                            <tr className="border-b border-slate-100 bg-slate-50 text-slate-500 uppercase font-bold">
                              <th className="p-3">Title</th>
                              <th className="p-3">Category</th>
                              <th className="p-3">Video Path (S3)</th>
                              <th className="p-3 text-center">Duration</th>
                              <th className="p-3 text-center">Order</th>
                              <th className="p-3 text-center">Status</th>
                              <th className="p-3 text-center">Actions</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {adminAnalytics.video_analytics.map(v => (
                              <tr key={v.id} className="hover:bg-slate-50/50">
                                <td className="p-3 font-bold text-slate-800">{v.title}</td>
                                <td className="p-3 text-slate-500">{v.category_name}</td>
                                <td className="p-3 text-slate-400 font-mono select-all truncate max-w-[200px]">{v.id}.mp4</td>
                                <td className="p-3 text-center text-slate-600 font-semibold">{formatTime(v.avg_watch_time)}</td>
                                <td className="p-3 text-center text-slate-600 font-semibold">{v.id}</td>
                                <td className="p-3 text-center">
                                  <span className={`px-2 py-1 rounded-full text-[10px] font-bold ${v.active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-500 border border-slate-200'}`}>
                                    {v.active ? 'Active' : 'Deactivated'}
                                  </span>
                                </td>
                                <td className="p-3 text-center">
                                  <div className="flex gap-2 justify-center">
                                    <button 
                                      onClick={() => {
                                        const originalVid = categories.flatMap(c => c.videos).find(ov => ov.id === v.id);
                                        const parentCat = categories.find(c => c.videos.some(ov => ov.id === v.id));
                                        
                                        setAdminVideoForm({
                                          id: v.id,
                                          title: v.title,
                                          description: originalVid?.description || '',
                                          category_id: parentCat?.id || '',
                                          thumbnail_url: originalVid?.thumbnail_url || '',
                                          video_url: originalVid?.video_url || '',
                                          duration_seconds: originalVid?.duration_seconds || 60,
                                          display_order: originalVid?.display_order || 1
                                        });
                                        setShowVideoFormModal(true);
                                      }}
                                      className="p-1.5 hover:bg-indigo-50 text-indigo-600 hover:text-indigo-700 rounded-lg transition-colors"
                                      title="Edit Video"
                                    >
                                      <Edit className="w-4 h-4" />
                                    </button>
                                    {v.active && (
                                      <button 
                                        onClick={() => handleDeactivateVideo(v.id)}
                                        className="p-1.5 hover:bg-rose-50 text-rose-600 hover:text-rose-700 rounded-lg transition-colors"
                                        title="Deactivate Video"
                                      >
                                        <Trash2 className="w-4 h-4" />
                                      </button>
                                    )}
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* ─── TAB: QUESTIONS ───────────────────────────────────────── */}
                {activeAdminTab === 'questions' && (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 animate-in fade-in duration-300">
                    {/* Unanswered Portal */}
                    <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm space-y-4">
                      <h3 className="font-bold text-slate-950 text-base flex items-center gap-2 border-b border-slate-50 pb-2">
                        <Info className="w-5 h-5 text-amber-500" /> Unanswered Questions ({adminAnalytics.unanswered_questions.length})
                      </h3>
                      
                      <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2">
                        {adminAnalytics.unanswered_questions.length === 0 ? (
                          <p className="text-slate-400 text-xs italic text-center py-12">No pending questions. Good job!</p>
                        ) : (
                          adminAnalytics.unanswered_questions.map(q => (
                            <div key={q.id} className="bg-slate-50 rounded-2xl p-4 border border-slate-100 space-y-2">
                              <div className="flex justify-between items-center text-[10px] text-slate-400 font-bold">
                                <span>{q.user} on "{q.video_title}"</span>
                                <span>{new Date(q.question_date).toLocaleDateString()}</span>
                              </div>
                              <p className="text-slate-700 text-xs font-semibold">{q.question}</p>
                              
                              {answeringQuestionId === q.id ? (
                                <div className="space-y-2 pt-2 border-t border-slate-200/60">
                                  <textarea 
                                    rows="2"
                                    value={adminAnswerText}
                                    onChange={e => setAdminAnswerText(e.target.value)}
                                    placeholder="Type your response..."
                                    className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                                  />
                                  <div className="flex justify-end gap-2">
                                    <button 
                                      onClick={() => setAnsweringQuestionId(null)} 
                                      className="px-3 py-1.5 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-lg text-xs font-bold"
                                    >
                                      Cancel
                                    </button>
                                    <button 
                                      onClick={() => handleAdminAnswer(q.id)} 
                                      className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-bold"
                                    >
                                      Submit Answer
                                    </button>
                                  </div>
                                </div>
                              ) : (
                                <button 
                                  onClick={() => {
                                    setAnsweringQuestionId(q.id);
                                    setAdminAnswerText('');
                                  }}
                                  className="mt-1 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-bold flex items-center gap-1 transition-colors"
                                >
                                  Answer Question
                                </button>
                              )}
                            </div>
                          ))
                        )}
                      </div>
                    </div>

                    {/* Question Archive */}
                    <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm space-y-4">
                      <h3 className="font-bold text-slate-950 text-base flex items-center gap-2 border-b border-slate-50 pb-2">
                        <HelpCircle className="w-5 h-5 text-indigo-600" /> Answered Questions Log
                      </h3>

                      <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2">
                        {adminAnalytics.questions.filter(q => q.answer).length === 0 ? (
                          <p className="text-slate-400 text-xs italic text-center py-12">No answered questions on record.</p>
                        ) : (
                          adminAnalytics.questions.filter(q => q.answer).map(q => (
                            <div key={q.id} className="bg-slate-50 rounded-2xl p-4 border border-slate-100 space-y-2">
                              <div className="flex justify-between items-center text-[10px] text-slate-400 font-bold">
                                <span>{q.user} on "{q.video_title}"</span>
                                <span>{new Date(q.question_date).toLocaleDateString()}</span>
                              </div>
                              <p className="text-slate-700 text-xs font-semibold">{q.question}</p>
                              
                              <div className="pl-3 border-l-2 border-indigo-600 bg-white/80 p-3 rounded-r-xl">
                                <p className="text-[10px] text-indigo-700 font-bold uppercase tracking-wider">Answer</p>
                                <p className="text-slate-700 text-xs mt-1">{q.answer}</p>
                                <span className="text-[9px] text-slate-400 block mt-2 text-right">Answered on: {new Date(q.answer_date).toLocaleDateString()}</span>
                              </div>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* Video record form modal (ADMIN CRUD) */}
      {showVideoFormModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl border border-slate-200 max-w-lg w-full overflow-hidden shadow-2xl animate-in zoom-in-95 duration-200">
            <div className="bg-slate-50 border-b border-slate-100 p-6 flex justify-between items-center">
              <h3 className="font-extrabold text-slate-900 text-lg">
                {adminVideoForm.id ? 'Edit Video Details' : 'Create Video Record'}
              </h3>
              <button onClick={() => setShowVideoFormModal(false)} className="p-1 bg-slate-200 hover:bg-slate-300 rounded-lg text-slate-500">
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveVideo} className="p-6 space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-500 block mb-1">Video Title</label>
                <input 
                  type="text" 
                  value={adminVideoForm.title}
                  onChange={e => setAdminVideoForm({...adminVideoForm, title: e.target.value})}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-bold text-slate-500 block mb-1">Description</label>
                <textarea 
                  rows="3"
                  value={adminVideoForm.description}
                  onChange={e => setAdminVideoForm({...adminVideoForm, description: e.target.value})}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-bold text-slate-500 block mb-1">Category</label>
                  <select 
                    value={adminVideoForm.category_id}
                    onChange={e => setAdminVideoForm({...adminVideoForm, category_id: e.target.value})}
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                    required
                  >
                    {categories.map(c => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-500 block mb-1">Display Order</label>
                  <input 
                    type="number" 
                    value={adminVideoForm.display_order}
                    onChange={e => setAdminVideoForm({...adminVideoForm, display_order: e.target.value})}
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                    required
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-bold text-slate-500 block mb-1">Duration (Seconds)</label>
                  <input 
                    type="number" 
                    value={adminVideoForm.duration_seconds}
                    onChange={e => setAdminVideoForm({...adminVideoForm, duration_seconds: e.target.value})}
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                    required
                  />
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-500 block mb-1">S3 Bucket Path / Video URL</label>
                  <input 
                    type="text" 
                    value={adminVideoForm.video_url}
                    onChange={e => setAdminVideoForm({...adminVideoForm, video_url: e.target.value})}
                    placeholder="s3://lala-learning-videos/videos/101.mp4"
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-bold text-slate-500 block mb-1">Thumbnail URL</label>
                <input 
                  type="text" 
                  value={adminVideoForm.thumbnail_url}
                  onChange={e => setAdminVideoForm({...adminVideoForm, thumbnail_url: e.target.value})}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
                />
              </div>

              <div className="flex justify-end gap-2.5 pt-4 border-t border-slate-100">
                <button 
                  type="button"
                  onClick={() => setShowVideoFormModal(false)}
                  className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition-colors"
                >
                  Cancel
                </button>
                <button 
                  type="submit"
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md shadow-indigo-100 transition-colors"
                >
                  Save Video
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
