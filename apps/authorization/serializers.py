from rest_framework.serializers import ModelSerializer
from rest_framework.fields import SerializerMethodField, ReadOnlyField
from .models import Courses
from ..authorization.serializers import UserProfileSerializer


class CreatorSerializerMixin:

    def get_creator(self, model_obj):
        creator = model_obj.creator
        return UserProfileSerializer(creator, context=self.context).data

class CoursePreviewSerializer(CreatorSerializerMixin, ModelSerializer):
    creator = SerializerMethodField()

    class Meta:
        model = Courses
        exclude = ("inv_code", "is_archive", "created_at", "teachers", "students",
                   "config_permission", "delete_permission")


class CourseProfileSerializer(CreatorSerializerMixin, ModelSerializer):
    creator = SerializerMethodField()
    course_id_base = ReadOnlyField()
    user_perms = SerializerMethodField(read_only=True)
    students = UserProfileSerializer(many=True, read_only=True, context={'exclude_fields': ['email']})
    teachers = UserProfileSerializer(many=True, read_only=True, context={'exclude_fields': ['email']})

    class Meta:
        model = Courses
        exclude = ("inv_code", "created_at",)

    def get_user_perms(self, model_obj):
        request = self.context["request"]
        user = request.user

        return {
            "is_creator": user.pk == model_obj.creator_id,
            "is_teacher": user.is_teacher,
            "is_admin": user.is_admin,
            "can_user_delete": model_obj.can_user_delete(user),
            "can_user_comment": model_obj.can_user_comment(user),
            "can_user_publish": model_obj.can_user_publish(user)
        }