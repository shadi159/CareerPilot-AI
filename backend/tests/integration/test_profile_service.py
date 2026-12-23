from uuid import uuid4
import pytest
from app.schemas.analysis_result import AnalysisResult,Skill
from app.core.enums import SkillReviewStatus
from app.services.analysis_service import request_analysis,process_analysis,owned_analysis,AnalysisConflict,AnalysisNotFound
from app.services.profile_service import change_profile,get_profile
from test_analysis_service import uploaded

def test_review_edit_restore_and_immutable_analysis(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    assert process_analysis(db_session,analysis.id)
    original=owned_analysis(db_session,user.id,analysis.id,details=True).analysis_result
    profile=get_profile(db_session,user.id,analysis.id)
    assert profile.revision==1 and profile.review_status=="draft"
    with pytest.raises(AnalysisNotFound):
        get_profile(db_session,uuid4(),analysis.id)
    with pytest.raises(AnalysisConflict):
        change_profile(db_session,user.id,analysis.id,1,action="confirm")
    edited=AnalysisResult.model_validate(profile.profile_data)
    edited.skills[0].review_status=SkillReviewStatus.CONFIRMED
    profile=change_profile(db_session,user.id,analysis.id,1,action="update",data=edited)
    assert profile.revision==2 and profile.review_status=="draft"
    profile=change_profile(db_session,user.id,analysis.id,2,action="confirm")
    assert profile.review_status=="reviewed" and profile.revision==3
    with pytest.raises(AnalysisConflict):
        change_profile(db_session,user.id,analysis.id,2,action="restore")
    edited.skills.append(Skill(name="Git",normalized_name="git",category="tools",source="user_provided",review_status="confirmed"))
    profile=change_profile(db_session,user.id,analysis.id,3,action="update",data=edited)
    assert profile.review_status=="modified" and profile.revision==4
    profile=change_profile(db_session,user.id,analysis.id,4,action="restore")
    assert profile.review_status=="draft" and profile.profile_data==original
    assert owned_analysis(db_session,user.id,analysis.id,details=True).analysis_result==original

def test_cannot_forge_ai_extraction(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    assert process_analysis(db_session,analysis.id)
    profile=get_profile(db_session,user.id,analysis.id)
    edited=AnalysisResult.model_validate(profile.profile_data)
    edited.skills[0].name="False claim"
    with pytest.raises(AnalysisConflict,match="marked user"):
        change_profile(db_session,user.id,analysis.id,1,action="update",data=edited)
