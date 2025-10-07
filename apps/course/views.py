from django.db.models import Q, Prefetch
from rest_framework.decorators import action
from rest_framework import viewsets, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .serializers import CoursePreviewSerializer, CourseProfileSerializer, AssignmentSerializer, SubmissionSerializer
from .models import Courses, Assignment, Submission
from apps.authorization.models import CustomUser


class CourseViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "course_id_base"
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["title", "section", "theme", "is_archive"]

    def get_serializer_class(self):
        if self.action in ["list", "get_own_courses"]:
            return CoursePreviewSerializer
        return CourseProfileSerializer

    def get_queryset(self):
        user = self.request.user
        
        queryset = Courses.objects.select_related("creator")

        if self.action in ["list", "retrieve"]:
            queryset = queryset.prefetch_related(
                Prefetch("teachers", queryset=CustomUser.objects.select_related("avatar")),
                Prefetch("students", queryset=CustomUser.objects.select_related("avatar"))
            )

        if self.action == "get_own_courses":
            return queryset.filter(creator_id=user.pk)

        if user.is_admin:
            return queryset
        elif user.is_student:
            return queryset.filter(
                student_invites__student=user,
                student_invites__status='accepted'
            )
        elif user.is_teacher:
            return queryset.filter(
               Q(teacher_invites__teacher=user, teacher_invites__status='accepted') | Q(creator=user)
           ).distinct()
            
        return queryset.none()

    @action(detail=False, methods=["get"])
    def get_own_courses(self, request):
        return Response({
            "courses": CoursePreviewSerializer(self.get_queryset(), many=True).data
        })

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance.has_user_on_course(request.user):
            raise PermissionDenied()

        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def perform_destroy(self, instance):
        if not instance.can_user_delete(self.request.user):
            raise PermissionDenied()
        super().perform_destroy(instance)


class AssignmentViewSet(viewsets.ModelViewSet):
    queryset = Assignment.objects.all()
    serializer_class = AssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        course_id = self.kwargs["course_id_base"]
        return self.queryset.filter(course__course_id_base=course_id)

    def perform_create(self, serializer):
        course = Courses.objects.get(course_id_base=self.kwargs["course_id_base"])
        serializer.save(course=course)


class SubmissionViewSet(viewsets.ModelViewSet):
    queryset = Submission.objects.all()
    serializer_class = SubmissionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        assignment_id = self.kwargs["assignment_pk"]
        return self.queryset.filter(assignment__id=assignment_id)

    def perform_create(self, serializer):
        assignment = Assignment.objects.get(pk=self.kwargs["assignment_pk"])
        serializer.save(assignment=assignment, student=self.request.user)

    @action(detail=False, methods=["get"], url_path="all-for-assignment")
    def all_for_assignment(self, request, course_id_base, assignment_pk):
        course = Courses.objects.get(course_id_base=course_id_base)
        if not request.user.is_teacher or not course.teachers.filter(pk=request.user.pk).exists():
            raise PermissionDenied("Only teachers of this course can view submissions.")

        submissions = Submission.objects.filter(assignment__id=assignment_pk, assignment__course=course)
        serializer = SubmissionSerializer(submissions, many=True)
        return Response(serializer.data)