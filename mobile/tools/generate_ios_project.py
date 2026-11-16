#!/usr/bin/env python3
"""Generate a deterministic Xcode project without third-party generators."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1] / 'ios'
PROJECT = ROOT / 'SimLahan.xcodeproj'
PROJECT.mkdir(exist_ok=True)
objects = {}

def identifier(name):
    return hashlib.sha256(name.encode()).hexdigest()[:24].upper()

def raw(value):
    if isinstance(value, dict): return '{ ' + ' '.join(f'{k} = {raw(v)};' for k,v in value.items()) + ' }'
    if isinstance(value, list): return '( ' + ', '.join(raw(v) for v in value) + ', )' if value else '( )'
    return json.dumps(str(value))

def add(object_key, isa, **kwargs):
    key=identifier(object_key); objects[key]={'isa':isa,**kwargs}; return key

sources = sorted([*(ROOT/'SimLahan').glob('*.swift'), *(ROOT/'SimLahan').glob('*.metal')])
tests = sorted([*(ROOT/'Tests').glob('*.swift'), *(ROOT/'PlatformTests').glob('*.swift')])
ui_tests = sorted((ROOT/'UITests').glob('*.swift'))
capture_sources=[p for p in sources if p.name!='AppEntry.swift']+sorted((ROOT/'StoreCapture').glob('*.swift'))
capture_tests=sorted((ROOT/'StoreCaptureUITests').glob('*.swift'))
app_refs=[]; app_build=[]; test_refs=[]; test_build=[]; ui_refs=[]; ui_build=[]; resource_refs=[]; resources=[]
capture_refs=[]; capture_build=[]; capture_ui_refs=[]; capture_ui_build=[]
for group,files,refs,builds in [('app',sources,app_refs,app_build),('test',tests,test_refs,test_build),('ui',ui_tests,ui_refs,ui_build),('capture',capture_sources,capture_refs,capture_build),('capture-ui',capture_tests,capture_ui_refs,capture_ui_build)]:
    for file in files:
        ref=add(group+':'+file.name,'PBXFileReference',lastKnownFileType='sourcecode.metal' if file.suffix=='.metal' else 'sourcecode.swift',path=str(file.relative_to(ROOT)),sourceTree='<group>')
        refs.append(ref); builds.append(add('build:'+group+file.name,'PBXBuildFile',fileRef=ref))
for file in ['SimLahan/PrivacyInfo.xcprivacy','SimLahan/Assets.xcassets']:
    kind='folder.assetcatalog' if file.endswith('xcassets') else 'text.xml'
    ref=add(file,'PBXFileReference',lastKnownFileType=kind,path=file,sourceTree='<group>')
    resource_refs.append(ref); resources.append(add('build:'+file,'PBXBuildFile',fileRef=ref))
app_product=add('product-app','PBXFileReference',explicitFileType='wrapper.application',path='SimLahan.app',sourceTree='BUILT_PRODUCTS_DIR')
test_product=add('product-test','PBXFileReference',explicitFileType='wrapper.cfbundle',path='SimLahanTests.xctest',sourceTree='BUILT_PRODUCTS_DIR')
ui_product=add('product-ui','PBXFileReference',explicitFileType='wrapper.cfbundle',path='SimLahanUITests.xctest',sourceTree='BUILT_PRODUCTS_DIR')
capture_product=add('product-capture','PBXFileReference',explicitFileType='wrapper.application',path='SimLahanCapture.app',sourceTree='BUILT_PRODUCTS_DIR')
capture_ui_product=add('product-capture-ui','PBXFileReference',explicitFileType='wrapper.cfbundle',path='SimLahanCaptureUITests.xctest',sourceTree='BUILT_PRODUCTS_DIR')
contract_ref=add('contract-fixture','PBXFileReference',lastKnownFileType='text.json',path='../contracts/satellite-bbox.json',sourceTree='<group>')
contract_build=add('build:contract-fixture','PBXBuildFile',fileRef=contract_ref)
capture_fixture=add('capture-fixture','PBXFileReference',lastKnownFileType='text.json',path='../store/fixtures/scenes.json',sourceTree='<group>')
capture_fixture_build=add('build:capture-fixture','PBXBuildFile',fileRef=capture_fixture)
products=add('products','PBXGroup',children=[app_product,test_product,ui_product,capture_product,capture_ui_product],name='Products',sourceTree='<group>')
capture_group=add('capture-group','PBXGroup',children=capture_refs+capture_ui_refs+[capture_fixture],name='Store screenshot targets (not shipped)',sourceTree='<group>')
main=add('main-group','PBXGroup',children=app_refs+test_refs+ui_refs+resource_refs+[contract_ref,capture_group,products],sourceTree='<group>')
app_phase=add('app-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=app_build,runOnlyForDeploymentPostprocessing='0')
test_phase=add('test-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=test_build,runOnlyForDeploymentPostprocessing='0')
ui_phase=add('ui-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=ui_build,runOnlyForDeploymentPostprocessing='0')
test_resources_phase=add('test-resources','PBXResourcesBuildPhase',buildActionMask='2147483647',files=[contract_build],runOnlyForDeploymentPostprocessing='0')
frameworks=add('app-frameworks','PBXFrameworksBuildPhase',buildActionMask='2147483647',files=[],runOnlyForDeploymentPostprocessing='0')
resources_phase=add('app-resources','PBXResourcesBuildPhase',buildActionMask='2147483647',files=resources,runOnlyForDeploymentPostprocessing='0')
capture_phase=add('capture-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=capture_build,runOnlyForDeploymentPostprocessing='0')
capture_ui_phase=add('capture-ui-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=capture_ui_build,runOnlyForDeploymentPostprocessing='0')
capture_resources=add('capture-resources','PBXResourcesBuildPhase',buildActionMask='2147483647',files=[add('capture-resource:'+ref,'PBXBuildFile',fileRef=ref) for ref in resource_refs]+[capture_fixture_build],runOnlyForDeploymentPostprocessing='0')
configs={}
for target in ['project','app','test','ui','capture','capture-ui']:
    items=[]
    for mode in ['Debug','Release']:
        settings={'SDKROOT':'iphoneos','IPHONEOS_DEPLOYMENT_TARGET':'17.0','SWIFT_VERSION':'5.0','CLANG_ENABLE_MODULES':'YES'}
        if target=='project':
            settings.update({'SWIFT_OPTIMIZATION_LEVEL':'-Onone' if mode=='Debug' else '-O','SWIFT_ACTIVE_COMPILATION_CONDITIONS':'DEBUG' if mode=='Debug' else '', 'ENABLE_TESTABILITY':'YES' if mode=='Debug' else 'NO'})
        if target in ['app','capture']:
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan','PRODUCT_NAME':'SimLahan','INFOPLIST_FILE':'SimLahan/Info.plist','CODE_SIGN_STYLE':'Automatic','TARGETED_DEVICE_FAMILY':'1,2','ASSETCATALOG_COMPILER_APPICON_NAME':'AppIcon','SUPPORTS_MACCATALYST':'NO','LD_RUNPATH_SEARCH_PATHS':['$(inherited)','@executable_path/Frameworks']})
        if target=='test':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.tests','PRODUCT_NAME':'SimLahanTests','GENERATE_INFOPLIST_FILE':'YES','TEST_HOST':'$(BUILT_PRODUCTS_DIR)/SimLahan.app/SimLahan','BUNDLE_LOADER':'$(TEST_HOST)','TARGETED_DEVICE_FAMILY':'1,2'})
        if target in ['ui','capture-ui']:
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.uitests','PRODUCT_NAME':'SimLahanUITests','GENERATE_INFOPLIST_FILE':'YES','TEST_TARGET_NAME':'SimLahan','TARGETED_DEVICE_FAMILY':'1,2','CODE_SIGN_STYLE':'Automatic'})
        if target=='capture':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.screenshots','PRODUCT_NAME':'SimLahanCapture'})
        if target=='capture-ui':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.screenshots.uitests','PRODUCT_NAME':'SimLahanCaptureUITests','TEST_TARGET_NAME':'SimLahanCapture'})
        items.append(add(target+mode,'XCBuildConfiguration',name=mode,buildSettings=settings))
    configs[target]=add(target+'configs','XCConfigurationList',buildConfigurations=items,defaultConfigurationIsVisible='0',defaultConfigurationName='Release')
app=add('app-target','PBXNativeTarget',name='SimLahan',productName='SimLahan',productType='com.apple.product-type.application',productReference=app_product,buildConfigurationList=configs['app'],buildPhases=[app_phase,frameworks,resources_phase],buildRules=[],dependencies=[])
proxy=add('test-proxy','PBXContainerItemProxy',containerPortal=identifier('project'),proxyType='1',remoteGlobalIDString=app,remoteInfo='SimLahan')
dependency=add('test-dependency','PBXTargetDependency',target=app,targetProxy=proxy)
test=add('test-target','PBXNativeTarget',name='SimLahanTests',productName='SimLahanTests',productType='com.apple.product-type.bundle.unit-test',productReference=test_product,buildConfigurationList=configs['test'],buildPhases=[test_phase,test_resources_phase],buildRules=[],dependencies=[dependency])
ui=add('ui-target','PBXNativeTarget',name='SimLahanUITests',productName='SimLahanUITests',productType='com.apple.product-type.bundle.ui-testing',productReference=ui_product,buildConfigurationList=configs['ui'],buildPhases=[ui_phase],buildRules=[],dependencies=[dependency])
capture=add('capture-target','PBXNativeTarget',name='SimLahanCapture',productName='SimLahanCapture',productType='com.apple.product-type.application',productReference=capture_product,buildConfigurationList=configs['capture'],buildPhases=[capture_phase,capture_resources],buildRules=[],dependencies=[])
capture_proxy=add('capture-proxy','PBXContainerItemProxy',containerPortal=identifier('project'),proxyType='1',remoteGlobalIDString=capture,remoteInfo='SimLahanCapture')
capture_dependency=add('capture-dependency','PBXTargetDependency',target=capture,targetProxy=capture_proxy)
capture_ui=add('capture-ui-target','PBXNativeTarget',name='SimLahanCaptureUITests',productName='SimLahanCaptureUITests',productType='com.apple.product-type.bundle.ui-testing',productReference=capture_ui_product,buildConfigurationList=configs['capture-ui'],buildPhases=[capture_ui_phase],buildRules=[],dependencies=[capture_dependency])
project=add('project','PBXProject',attributes={'LastUpgradeCheck':'1600','BuildIndependentTargetsInParallel':'YES','TargetAttributes':{ui:{'TestTargetID':app},capture_ui:{'TestTargetID':capture}}},buildConfigurationList=configs['project'],compatibilityVersion='Xcode 14.0',developmentRegion='id',hasScannedForEncodings='0',knownRegions=['id','en','Base'],mainGroup=main,productRefGroup=products,projectDirPath='',projectRoot='',targets=[app,test,ui,capture,capture_ui])
content='// !$*UTF8*$!\n'+raw({'archiveVersion':'1','classes':{},'objectVersion':'56','objects':objects,'rootObject':project})+'\n'
(PROJECT/'project.pbxproj').write_text(content)
scheme=PROJECT/'xcshareddata/xcschemes';scheme.mkdir(parents=True,exist_ok=True)
def entry(target,name,product):
    return f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{target}" BuildableName="{product}" BlueprintName="{name}" ReferencedContainer="container:SimLahan.xcodeproj"/>'
app_ref=entry(app,'SimLahan','SimLahan.app');test_ref=entry(test,'SimLahanTests','SimLahanTests.xctest');ui_ref=entry(ui,'SimLahanUITests','SimLahanUITests.xctest')
(scheme/'SimLahan.xcscheme').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{app_ref}</BuildActionEntry></BuildActionEntries></BuildAction>
<TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"><Testables><TestableReference skipped="NO">{test_ref}</TestableReference><TestableReference skipped="NO">{ui_ref}</TestableReference></Testables></TestAction>
<LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" debugServiceExtension="internal" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{app_ref}</BuildableProductRunnable></LaunchAction>
<ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{app_ref}</BuildableProductRunnable></ProfileAction>
<AnalyzeAction buildConfiguration="Debug"/><ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>''')
print('Generated Xcode project:',len(sources),'application source files,',len(tests),'unit-test files,',len(ui_tests),'UI-test files')
capture_ref=entry(capture,'SimLahanCapture','SimLahanCapture.app')
capture_ui_ref=entry(capture_ui,'SimLahanCaptureUITests','SimLahanCaptureUITests.xctest')
(scheme/'SimLahanStoreCapture.xcscheme').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="NO" buildForArchiving="NO" buildForAnalyzing="YES">{capture_ref}</BuildActionEntry></BuildActionEntries></BuildAction>
<TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"><Testables><TestableReference skipped="NO" parallelizable="NO">{capture_ui_ref}</TestableReference></Testables></TestAction>
<LaunchAction buildConfiguration="Debug" launchStyle="0" useCustomWorkingDirectory="NO"><BuildableProductRunnable runnableDebuggingMode="0">{capture_ref}</BuildableProductRunnable></LaunchAction>
<AnalyzeAction buildConfiguration="Debug"/>
</Scheme>''')
