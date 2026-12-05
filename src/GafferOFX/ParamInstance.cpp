//////////////////////////////////////////////////////////////////////////
//
//  Copyright ( c ) 2026, Lucien Fostier. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//     * Redistributions of source code must retain the above copyright
//       notice, this list of conditions and the following disclaimer.
//
//     * Redistributions in binary form must reproduce the above copyright
//       notice, this list of conditions and the following disclaimer in the
//       documentation and/or other materials provided with the distribution.
//
//     * Neither the name of Image Engine Design nor the names of any
//       other contributors to this software may be used to endorse or
//       promote products derived from this software without specific prior
//       written permission.
//
//  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
//  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
//  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
//  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
//  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES ( INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION ) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT ( INCLUDING
//  NEGLIGENCE OR OTHERWISE ) ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////
#include "GafferOFX/ParamInstance.h"

#include "GafferOFX/OFXImageNode.h"
#include "GafferOFX/ParamAlgo.h"

#include "Gaffer/CompoundNumericPlug.h"
#include "Gaffer/PlugAlgo.h"
#include "Gaffer/StringPlug.h"
#include "Gaffer/TypedPlug.h"
#include "Gaffer/ValuePlug.h"

#include "IECore/CompoundData.h"
#include "IECore/Exception.h"
#include "IECore/StringAlgo.h"

#include <cmath>
#include <sstream>

using namespace Gaffer;
using namespace GafferOFX;

// OFX time-aware parameter setters ignore the time argument. Per-parameter
// animation is out of scope; values live on the corresponding Gaffer plugs.
namespace
{

// RAII scope that tells `OFXImageNode` the current plug value change
// originates from a plugin call (`paramSetValue`), so `plugSet` does not
// dispatch `instanceChanged( kOfxChangeUserEdited )`. The OFX host's
// `paramChangedByPlugin()` dispatches with `kOfxChangePluginEdited`
// instead.
struct SettingFromPluginScope
{
	OFXImageNode *node;
	SettingFromPluginScope( OFXImageNode *n ) : node( n ) { node->setSettingFromPlugin( true ); }
	~SettingFromPluginScope() { node->setSettingFromPlugin( false ); }
};

} // namespace

GafferOFX::StalePlugsException::StalePlugsException( const std::string &paramName, const std::string &expected, const std::string &actual )
	: IECore::Exception( "OFX parameters out of date for \"" + paramName + "\" - reload the plugin (expected " + expected + ", got " + actual + ")" )
{
}

IntegerInstance::IntegerInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::IntegerInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	// Bind to the existing plug, finding and validating it without
	// creating anything.
	auto* plugParent = m_effect->node()->parametersPlug();
	int defaultValue = 0;
	try { defaultValue = descriptor.getProperties().getIntProperty( kOfxParamPropDefault ); } catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	IntPlug *plug = plugParent->getChild<IntPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "IntPlug default " + std::to_string( defaultValue ), plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus IntegerInstance::get( int& i )
{
	auto* plug = static_cast<IntPlug*>( m_plug );
	if( plug )
	{
		i = plug->getValue();
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus IntegerInstance::get( OfxTime time, int& i )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( i );
}

OfxStatus IntegerInstance::set( int value )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<IntPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( value );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus IntegerInstance::set( OfxTime time, int value )
{
	return set( value );
}

GafferOFX::DoubleInstance::DoubleInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::DoubleInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	double defaultValue = 0.0;
	try { defaultValue = descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault ); } catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	FloatPlug *plug = plugParent->getChild<FloatPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != ParamAlgo::floatForOFXDefault( defaultValue ) )
	{
		throw StalePlugsException( name, "FloatPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus DoubleInstance::get( double& d )
{
	auto* plug = static_cast<FloatPlug*>( m_plug );
	if( plug )
	{
		d = plug->getValue();
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus DoubleInstance::get( OfxTime time, double& d )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( d );
}

OfxStatus DoubleInstance::set( double value )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<FloatPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( ParamAlgo::floatForOFXDefault( value ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus DoubleInstance::set( OfxTime time, double value )
{
	return set( value );
}

OfxStatus DoubleInstance::derive( OfxTime /*time*/, double& )
{
	return kOfxStatErrMissingHostFeature;
}

OfxStatus DoubleInstance::integrate( OfxTime /*time1*/, OfxTime /*time2*/, double& )
{
	return kOfxStatErrMissingHostFeature;
}

GafferOFX::BooleanInstance::BooleanInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::BooleanInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	bool defaultValue = false;
	try { defaultValue = descriptor.getProperties().getIntProperty( kOfxParamPropDefault ) != 0; } catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	BoolPlug *plug = plugParent->getChild<BoolPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "BoolPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus BooleanInstance::get( bool& b )
{
	auto* plug = static_cast<BoolPlug*>( m_plug );
	if( plug )
	{
		b = plug->getValue();
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus BooleanInstance::get( OfxTime time, bool& b )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( b );
}

OfxStatus BooleanInstance::set( bool v )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<BoolPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( v );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus BooleanInstance::set( OfxTime time, bool v )
{
	return set( v );
}

GafferOFX::ChoiceInstance::ChoiceInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::ChoiceInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	int defaultValue = 0;
	try { defaultValue = descriptor.getProperties().getIntProperty( kOfxParamPropDefault ); } catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	IntPlug *plug = plugParent->getChild<IntPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "IntPlug Choice default " + std::to_string( defaultValue ), plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus ChoiceInstance::get( int& i )
{
	auto* plug = static_cast<IntPlug*>( m_plug );
	if( plug )
	{
		i = plug->getValue();
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus ChoiceInstance::get( OfxTime time, int& i )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( i );
}

OfxStatus ChoiceInstance::set( int value )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<IntPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( value );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus ChoiceInstance::set( OfxTime time, int value )
{
	return set( value );
}

GafferOFX::RGBAInstance::RGBAInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::RGBAInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::Color4f defaultValue(0.0f, 0.0f, 0.0f, 1.0f);
	try {
		double vals[4];
		descriptor.getProperties().getDoublePropertyN(kOfxParamPropDefault, vals, 4);
		defaultValue = Imath::Color4f( ParamAlgo::floatForOFXDefault( vals[0] ), ParamAlgo::floatForOFXDefault( vals[1] ), ParamAlgo::floatForOFXDefault( vals[2] ), ParamAlgo::floatForOFXDefault( vals[3] ) );
	} catch (...) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	Color4fPlug *plug = plugParent->getChild<Color4fPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "Color4fPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus RGBAInstance::get( double& r, double& g, double& b, double& a )
{
	auto* plug = static_cast<Color4fPlug*>( m_plug );
	if( plug )
	{
		Imath::Color4f c = plug->getValue();
		r = c.r; g = c.g; b = c.b; a = c.a;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus RGBAInstance::get( OfxTime time, double& r, double& g, double& b, double& a )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( r, g, b, a );
}

OfxStatus RGBAInstance::set( double r, double g, double b, double a )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<Color4fPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( Imath::Color4f( ParamAlgo::floatForOFXDefault( r ), ParamAlgo::floatForOFXDefault( g ), ParamAlgo::floatForOFXDefault( b ), ParamAlgo::floatForOFXDefault( a ) ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus RGBAInstance::set( OfxTime time, double r, double g, double b, double a )
{
	return set( r, g, b, a );
}

GafferOFX::RGBInstance::RGBInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::RGBInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::Color3f defaultValue( 0.0f );
	try {
		defaultValue.x = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 0 ) );
		defaultValue.y = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 1 ) );
		defaultValue.z = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 2 ) );
	} catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	Color3fPlug *plug = plugParent->getChild<Color3fPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "Color3fPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus RGBInstance::get( double& r, double& g, double& b )
{
	auto* plug = static_cast<Color3fPlug*>( m_plug );
	if( plug )
	{
		Imath::Color3f c = plug->getValue();
		r = c.x; g = c.y; b = c.z;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus RGBInstance::get( OfxTime time, double& r, double& g, double& b )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( r, g, b );
}

OfxStatus RGBInstance::set( double r, double g, double b )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<Color3fPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( Imath::Color3f( ParamAlgo::floatForOFXDefault( r ), ParamAlgo::floatForOFXDefault( g ), ParamAlgo::floatForOFXDefault( b ) ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus RGBInstance::set( OfxTime time, double r, double g, double b )
{
	return set( r, g, b );
}

GafferOFX::Double2DInstance::Double2DInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::Double2DInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::V2f defaultValue( 0.0f );
	try {
		defaultValue.x = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 0 ) );
		defaultValue.y = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 1 ) );
	} catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	V2fPlug *plug = plugParent->getChild<V2fPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "V2fPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus Double2DInstance::get( double& x, double& y )
{
	auto* plug = static_cast<V2fPlug*>( m_plug );
	if( plug )
	{
		Imath::V2f v = plug->getValue();
		x = v.x; y = v.y;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Double2DInstance::get( OfxTime time, double& x, double& y )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( x, y );
}

OfxStatus Double2DInstance::set( double x, double y )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<V2fPlug*>( m_plug );
	if( plug )
	{
		{
			SettingFromPluginScope scope( node );
			plug->setValue( Imath::V2f( ParamAlgo::floatForOFXDefault( x ), ParamAlgo::floatForOFXDefault( y ) ) );
		}
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Double2DInstance::set( OfxTime time, double x, double y )
{
	return set( x, y );
}

GafferOFX::Integer2DInstance::Integer2DInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::Integer2DInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::V2i defaultValue( 0 );
	try {
		defaultValue.x = descriptor.getProperties().getIntProperty( kOfxParamPropDefault, 0 );
		defaultValue.y = descriptor.getProperties().getIntProperty( kOfxParamPropDefault, 1 );
	} catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	V2iPlug *plug = plugParent->getChild<V2iPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "V2iPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus Integer2DInstance::get( int& x, int& y )
{
	auto* plug = static_cast<V2iPlug*>( m_plug );
	if( plug )
	{
		Imath::V2i v = plug->getValue();
		x = v.x; y = v.y;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Integer2DInstance::get( OfxTime time, int& x, int& y )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( x, y );
}

OfxStatus Integer2DInstance::set( int x, int y )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<V2iPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( Imath::V2i( x, y ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Integer2DInstance::set( OfxTime time, int x, int y )
{
	return set( x, y );
}

GafferOFX::Double3DInstance::Double3DInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::Double3DInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::V3f defaultValue( 0.0f );
	try {
		defaultValue.x = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 0 ) );
		defaultValue.y = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 1 ) );
		defaultValue.z = ParamAlgo::floatForOFXDefault( descriptor.getProperties().getDoubleProperty( kOfxParamPropDefault, 2 ) );
	} catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	V3fPlug *plug = plugParent->getChild<V3fPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "V3fPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus Double3DInstance::get( double& x, double& y, double& z )
{
	auto* plug = static_cast<V3fPlug*>( m_plug );
	if( plug )
	{
		Imath::V3f v = plug->getValue();
		x = v.x; y = v.y; z = v.z;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Double3DInstance::get( OfxTime time, double& x, double& y, double& z )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( x, y, z );
}

OfxStatus Double3DInstance::set( double x, double y, double z )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<V3fPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( Imath::V3f( ParamAlgo::floatForOFXDefault( x ), ParamAlgo::floatForOFXDefault( y ), ParamAlgo::floatForOFXDefault( z ) ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Double3DInstance::set( OfxTime time, double x, double y, double z )
{
	return set( x, y, z );
}

GafferOFX::Integer3DInstance::Integer3DInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::Integer3DInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	Imath::V3i defaultValue( 0 );
	try {
		defaultValue.x = descriptor.getProperties().getIntProperty( kOfxParamPropDefault, 0 );
		defaultValue.y = descriptor.getProperties().getIntProperty( kOfxParamPropDefault, 1 );
		defaultValue.z = descriptor.getProperties().getIntProperty( kOfxParamPropDefault, 2 );
	} catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	V3iPlug *plug = plugParent->getChild<V3iPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "V3iPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus Integer3DInstance::get( int& x, int& y, int& z )
{
	auto* plug = static_cast<V3iPlug*>( m_plug );
	if( plug )
	{
		Imath::V3i v = plug->getValue();
		x = v.x; y = v.y; z = v.z;
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Integer3DInstance::get( OfxTime time, int& x, int& y, int& z )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( x, y, z );
}

OfxStatus Integer3DInstance::set( int x, int y, int z )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<V3iPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( Imath::V3i( x, y, z ) );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus Integer3DInstance::set( OfxTime time, int x, int y, int z )
{
	return set( x, y, z );
}

PushbuttonInstance::PushbuttonInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::PushbuttonInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	BoolPlug *plug = plugParent->getChild<BoolPlug>( paramName );
	if( !plug || plug->direction() != Plug::In )
	{
		throw StalePlugsException( name, "BoolPlug pushbutton", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

GafferOFX::StringInstance::StringInstance( GafferOFX::EffectImageInstance* effect, const std::string& name, OFX::Host::Param::Descriptor& descriptor ) : OFX::Host::Param::StringInstance( descriptor, effect ), m_effect( effect ), m_descriptor( descriptor )
{
	auto* plugParent = m_effect->node()->parametersPlug();
	std::string defaultValue;
	try { defaultValue = descriptor.getProperties().getStringProperty( kOfxParamPropDefault ); } catch( ... ) {}
	const std::string paramName = ParamAlgo::plugName( descriptor.getName() );
	StringPlug *plug = plugParent->getChild<StringPlug>( paramName );
	if( !plug || plug->direction() != Plug::In || plug->defaultValue() != defaultValue )
	{
		throw StalePlugsException( name, "StringPlug", plug ? "mismatched plug" : "missing plug" );
	}
	m_plug = plug;
}

OfxStatus StringInstance::get( std::string& s )
{
	auto* plug = static_cast<StringPlug*>( m_plug );
	if( plug )
	{
		s = plug->getValue();
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus StringInstance::get( OfxTime time, std::string& s )
{
	Gaffer::Context::EditableScope timeScope( Gaffer::Context::current() );
	timeScope.setFrame( time );
	return get( s );
}

OfxStatus StringInstance::set( const char* s )
{
	auto* node = m_effect->node();
	if( !m_effect->paramSetAllowed( m_descriptor.getName() ) )
	{
		return kOfxStatFailed;
	}
	auto* plug = static_cast<StringPlug*>( m_plug );
	if( plug )
	{
		SettingFromPluginScope scope( node );
		plug->setValue( s );
		return kOfxStatOK;
	}
	return kOfxStatFailed;
}

OfxStatus StringInstance::set( OfxTime time, const char* s )
{
	return set( s );
}
