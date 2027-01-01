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
app_refs=[]; app_build=[]; test_refs=[]; test_build=[]; ui_refs=[]; ui_build=[]; resource_refs=[]; resources=[]
for group,files,refs,builds in [('app',sources,app_refs,app_build),('test',tests,test_refs,test_build),('ui',ui_tests,ui_refs,ui_build)]:
    for file in files:
        ref=add(group+':'+file.name,'PBXFileReference',lastKnownFileType='sourcecode.metal' if file.suffix=='.metal' else 'sourcecode.swift',path=str(file.relative_to(ROOT)),sourceTree='<group>')
        refs.append(ref); builds.append(add('build:'+group+file.name,'PBXBuildFile',fileRef=ref))
fonts=[str(path.relative_to(ROOT)) for path in sorted((ROOT/'SimLahan'/'Fonts').glob('*.ttf'))]
for file in ['SimLahan/PrivacyInfo.xcprivacy','SimLahan/Assets.xcassets',*fonts]:
    kind='folder.assetcatalog' if file.endswith('xcassets') else 'file' if file.endswith('.ttf') else 'text.xml'
    ref=add(file,'PBXFileReference',lastKnownFileType=kind,path=file,sourceTree='<group>')
    resource_refs.append(ref); resources.append(add('build:'+file,'PBXBuildFile',fileRef=ref))
app_product=add('product-app','PBXFileReference',explicitFileType='wrapper.application',path='SimLahan.app',sourceTree='BUILT_PRODUCTS_DIR')
test_product=add('product-test','PBXFileReference',explicitFileType='wrapper.cfbundle',path='SimLahanTests.xctest',sourceTree='BUILT_PRODUCTS_DIR')
ui_product=add('product-ui','PBXFileReference',explicitFileType='wrapper.cfbundle',path='SimLahanUITests.xctest',sourceTree='BUILT_PRODUCTS_DIR')
contract_refs=[];contract_build=[]
for key,file in [('contract-fixture','satellite-bbox.json'),('contract-kawasan','kawasan-screen.json'),('contract-loi','loi-form.json'),('contract-page','page-blocks.json'),('contract-command','command-blocks.json'),('contract-screens','app-screens.json')]:
    ref=add(key,'PBXFileReference',lastKnownFileType='text.json',path='../contracts/'+file,sourceTree='<group>')
    contract_refs.append(ref);contract_build.append(add('build:'+key,'PBXBuildFile',fileRef=ref))
products=add('products','PBXGroup',children=[app_product,test_product,ui_product],name='Products',sourceTree='<group>')
main=add('main-group','PBXGroup',children=app_refs+test_refs+ui_refs+resource_refs+contract_refs+[products],sourceTree='<group>')
app_phase=add('app-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=app_build,runOnlyForDeploymentPostprocessing='0')
test_phase=add('test-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=test_build,runOnlyForDeploymentPostprocessing='0')
ui_phase=add('ui-sources','PBXSourcesBuildPhase',buildActionMask='2147483647',files=ui_build,runOnlyForDeploymentPostprocessing='0')
test_resources_phase=add('test-resources','PBXResourcesBuildPhase',buildActionMask='2147483647',files=contract_build,runOnlyForDeploymentPostprocessing='0')
frameworks=add('app-frameworks','PBXFrameworksBuildPhase',buildActionMask='2147483647',files=[],runOnlyForDeploymentPostprocessing='0')
resources_phase=add('app-resources','PBXResourcesBuildPhase',buildActionMask='2147483647',files=resources,runOnlyForDeploymentPostprocessing='0')
configs={}
for target in ['project','app','test','ui']:
    items=[]
    for mode in ['Debug','Release']:
        settings={'SDKROOT':'iphoneos','IPHONEOS_DEPLOYMENT_TARGET':'17.0','SWIFT_VERSION':'5.0','CLANG_ENABLE_MODULES':'YES'}
        if target=='project':
            settings.update({'SWIFT_OPTIMIZATION_LEVEL':'-Onone' if mode=='Debug' else '-O','SWIFT_ACTIVE_COMPILATION_CONDITIONS':'DEBUG' if mode=='Debug' else '', 'ENABLE_TESTABILITY':'YES' if mode=='Debug' else 'NO'})
        if target=='app':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan','PRODUCT_NAME':'SimLahan','INFOPLIST_FILE':'SimLahan/Info.plist','CODE_SIGN_STYLE':'Automatic','TARGETED_DEVICE_FAMILY':'1,2','ASSETCATALOG_COMPILER_APPICON_NAME':'AppIcon','ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME':'AccentColor','SUPPORTS_MACCATALYST':'NO','LD_RUNPATH_SEARCH_PATHS':['$(inherited)','@executable_path/Frameworks']})
        if target=='test':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.tests','PRODUCT_NAME':'SimLahanTests','GENERATE_INFOPLIST_FILE':'YES','TEST_HOST':'$(BUILT_PRODUCTS_DIR)/SimLahan.app/SimLahan','BUNDLE_LOADER':'$(TEST_HOST)','TARGETED_DEVICE_FAMILY':'1,2'})
        if target=='ui':
            settings.update({'PRODUCT_BUNDLE_IDENTIFIER':'id.web.ptijs.simlahan.uitests','PRODUCT_NAME':'SimLahanUITests','GENERATE_INFOPLIST_FILE':'YES','TEST_TARGET_NAME':'SimLahan','TARGETED_DEVICE_FAMILY':'1,2','CODE_SIGN_STYLE':'Automatic'})
        items.append(add(target+mode,'XCBuildConfiguration',name=mode,buildSettings=settings))
    configs[target]=add(target+'configs','XCConfigurationList',buildConfigurations=items,defaultConfigurationIsVisible='0',defaultConfigurationName='Release')
app=add('app-target','PBXNativeTarget',name='SimLahan',productName='SimLahan',productType='com.apple.product-type.application',productReference=app_product,buildConfigurationList=configs['app'],buildPhases=[app_phase,frameworks,resources_phase],buildRules=[],dependencies=[])
proxy=add('test-proxy','PBXContainerItemProxy',containerPortal=identifier('project'),proxyType='1',remoteGlobalIDString=app,remoteInfo='SimLahan')
dependency=add('test-dependency','PBXTargetDependency',target=app,targetProxy=proxy)
test=add('test-target','PBXNativeTarget',name='SimLahanTests',productName='SimLahanTests',productType='com.apple.product-type.bundle.unit-test',productReference=test_product,buildConfigurationList=configs['test'],buildPhases=[test_phase,test_resources_phase],buildRules=[],dependencies=[dependency])
ui=add('ui-target','PBXNativeTarget',name='SimLahanUITests',productName='SimLahanUITests',productType='com.apple.product-type.bundle.ui-testing',productReference=ui_product,buildConfigurationList=configs['ui'],buildPhases=[ui_phase],buildRules=[],dependencies=[dependency])
project=add('project','PBXProject',attributes={'LastUpgradeCheck':'1600','BuildIndependentTargetsInParallel':'YES','TargetAttributes':{ui:{'TestTargetID':app}}},buildConfigurationList=configs['project'],compatibilityVersion='Xcode 14.0',developmentRegion='id',hasScannedForEncodings='0',knownRegions=['id','en','Base'],mainGroup=main,productRefGroup=products,projectDirPath='',projectRoot='',targets=[app,test,ui])
content='// !$*UTF8*$!\n'+raw({'archiveVersion':'1','classes':{},'objectVersion':'56','objects':objects,'rootObject':project})+'\n'
(PROJECT/'project.pbxproj').write_text(content)
scheme=PROJECT/'xcshareddata/xcschemes';scheme.mkdir(parents=True,exist_ok=True)
def entry(target,name,product):
    return f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{target}" BuildableName="{product}" BlueprintName="{name}" ReferencedContainer="container:SimLahan.xcodeproj"/>'
app_ref=entry(app,'SimLahan','SimLahan.app');test_ref=entry(test,'SimLahanTests','SimLahanTests.xctest');ui_ref=entry(ui,'SimLahanUITests','SimLahanUITests.xctest')
# Tanpa rekaman atau tangkapan layar otomatis: perekamnya (SimRenderServer) memakai memori 2,8 GB lebih. Tes mengambil tangkapan layarnya sendiri.
(scheme/'SimLahan.xcscheme').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{app_ref}</BuildActionEntry></BuildActionEntries></BuildAction>
<TestAction buildConfiguration="Debug" preferredScreenCaptureFormat="screenshots" systemAttachmentLifetime="keepNever" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"><Testables><TestableReference skipped="NO">{test_ref}</TestableReference><TestableReference skipped="NO">{ui_ref}</TestableReference></Testables></TestAction>
<LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" debugServiceExtension="internal" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{app_ref}</BuildableProductRunnable></LaunchAction>
<ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{app_ref}</BuildableProductRunnable></ProfileAction>
<AnalyzeAction buildConfiguration="Debug"/><ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>''')
print('Generated Xcode project:',len(sources),'application source files,',len(tests),'unit-test files,',len(ui_tests),'UI-test files')
