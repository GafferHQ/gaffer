//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Lucien Fostier. All rights reserved.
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
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
//  NONINFRINGEMENT) OR OTHERWISE ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////
#include "GafferOFX/ClipInstance.h"

#include "GafferOFX/EffectImageInstance.h"
#include "GafferOFX/Host.h"
#include "GafferOFX/OFXImageNode.h"

#include "Gaffer/Context.h"

#include "GafferImage/ImagePlug.h"

#include "IECore/Exception.h"

#include <cmath>
#include <iostream>
#include <limits>

using namespace GafferOFX;

namespace
{
const int       kPalSizeXPixels = 720;
const int       kPalSizeYPixels = 576;

// Pixel counts feed `int`-typed index arithmetic, so reject invalid or
// oversized bounds before allocating.
size_t checkedPixelCount( int width, int height )
{
	if( width <= 0 || height <= 0 )
	{
		throw IECore::Exception( "OFX invalid image bounds" );
	}
	const size_t pixels = (size_t)width * (size_t)height;
	if( pixels > (size_t)std::numeric_limits<int>::max() )
	{
		throw IECore::Exception( "OFX image bounds too large" );
	}
	return pixels;
}
}

GafferOFX::Image::Image( ClipInstance &clip, OfxTime time, int view, const OfxRectI *bounds, const OfxRectD *regionOfDefinition )
	: OFX::Host::ImageEffect::Image( clip )
	, m_data(nullptr)
{
	const OfxRectD rod = regionOfDefinition ? *regionOfDefinition : clip.getRegionOfDefinition( time );

	OfxRectI imageBounds;
	if( bounds )
	{
		imageBounds = *bounds;
	}
	else
	{
		imageBounds.x1 = (int)std::floor( rod.x1 );
		imageBounds.y1 = (int)std::floor( rod.y1 );
		imageBounds.x2 = (int)std::ceil( rod.x2 );
		imageBounds.y2 = (int)std::ceil( rod.y2 );
	}

	const int width = imageBounds.x2 - imageBounds.x1;
	const int height = imageBounds.y2 - imageBounds.y1;

	// The image components must match the buffer layout the plugin reads.
	// Mask clips only support `Alpha`, so we give them single-channel
	// images. All other clips receive RGBA-interleaved data. If the two
	// disagree, the plugin computes `pixelBytes = 4` against a
	// `rowBytes = width * 16` stride, reads every fourth float, and
	// produces output at a quarter of the expected resolution.
	const std::string &clipComps = clip.getComponents();
	if( clipComps == kOfxImageComponentAlpha )
	{
		m_components = 1;
	}
	else
	{
		m_components = 4;
	}

	const size_t pixelCount = checkedPixelCount( width, height );
	if( width > std::numeric_limits<int>::max() / ( m_components * (int)sizeof(float) ) )
	{
		throw IECore::Exception( "OFX image row too large" );
	}
	m_data.reset( new float[pixelCount * m_components]() );

	OfxRectI rodBounds;
	rodBounds.x1 = (int)std::floor( rod.x1 );
	rodBounds.y1 = (int)std::floor( rod.y1 );
	rodBounds.x2 = (int)std::ceil( rod.x2 );
	rodBounds.y2 = (int)std::ceil( rod.y2 );

	setDoubleProperty(kOfxImageEffectPropRenderScale, 1.0, 0);
	setDoubleProperty(kOfxImageEffectPropRenderScale, 1.0, 1);

	setPointerProperty(kOfxImagePropData, m_data.get());

	setIntProperty(kOfxImagePropBounds, imageBounds.x1, 0);
	setIntProperty(kOfxImagePropBounds, imageBounds.y1, 1);
	setIntProperty(kOfxImagePropBounds, imageBounds.x2, 2);
	setIntProperty(kOfxImagePropBounds, imageBounds.y2, 3);

	setIntProperty(kOfxImagePropRegionOfDefinition, rodBounds.x1, 0);
	setIntProperty(kOfxImagePropRegionOfDefinition, rodBounds.y1, 1);
	setIntProperty(kOfxImagePropRegionOfDefinition, rodBounds.x2, 2);
	setIntProperty(kOfxImagePropRegionOfDefinition, rodBounds.y2, 3);

	setStringProperty(kOfxImageEffectPropPixelDepth, kOfxBitDepthFloat);
	setStringProperty(
		kOfxImageEffectPropComponents,
		m_components == 1 ? kOfxImageComponentAlpha : kOfxImageComponentRGBA
	);

	setIntProperty(kOfxImagePropRowBytes, width * m_components * (int)sizeof(float));

	setStringProperty(kOfxImagePropField, kOfxImageFieldNone);
}

OfxRGBAColourF* Image::pixel( int x, int y ) const
{
	// `assert` calls are compiled out in release builds, so a component
	// mismatch would silently reinterpret the buffer. We also guard at
	// runtime.
	if( m_components != 4 )
	{
		assert( false );
		return nullptr;
	}
	OfxRectI bounds = getBounds();

	if ((x >= bounds.x1) && ( x< bounds.x2) && ( y >= bounds.y1) && ( y < bounds.y2) )
	{
		int rowBytes = getIntProperty(kOfxImagePropRowBytes);
		float* data = m_data.get();
		int offset = (y - bounds.y1) * (rowBytes / (int)sizeof(float)) + (x - bounds.x1) * m_components;
		return reinterpret_cast<OfxRGBAColourF*>( &data[offset] );
	}

	return nullptr;
}

float* Image::alphaPixel( int x, int y ) const
{
	if( m_components != 1 )
	{
		assert( false );
		return nullptr;
	}
	OfxRectI bounds = getBounds();

	if ((x >= bounds.x1) && ( x< bounds.x2) && ( y >= bounds.y1) && ( y < bounds.y2) )
	{
		int rowBytes = getIntProperty(kOfxImagePropRowBytes);
		float* data = m_data.get();
		int offset = (y - bounds.y1) * (rowBytes / (int)sizeof(float)) + (x - bounds.x1) * m_components;
		return &data[offset];
	}

	return nullptr;
}

Image::~Image()
{
}

GafferOFX::ClipInstance::ClipInstance(
GafferOFX::EffectImageInstance* effect,
OFX::Host::ImageEffect::ClipDescriptor* desc )
: OFX::Host::ImageEffect::ClipInstance( effect, *desc ), m_effect( effect ), m_name( desc->getName() )
{
}

GafferOFX::ClipInstance::~ClipInstance()
{
}

Image* ClipInstance::getOutputImage()
{
	auto *renderState = EffectImageInstance::currentRenderState();
	return renderState ? static_cast<Image*>( renderState->outputImage ) : nullptr;
}

const std::string &ClipInstance::getUnmappedBitDepth() const
{
	static const std::string v( kOfxBitDepthFloat );
	return v;
}

const std::string &ClipInstance::getUnmappedComponents() const
{
	static const std::string v( kOfxImageComponentRGBA );
	return v;
}

const std::string &ClipInstance::getPremult() const
{
	static const std::string v( kOfxImagePreMultiplied );
	return v;
}

double ClipInstance::getAspectRatio() const
{
	return m_effect->getProjectPixelAspectRatio();
}

double ClipInstance::getFrameRate() const
{
	if( auto context = Gaffer::Context::current() )
	{
		return context->getFramesPerSecond();
	}
	return 24.0;
}

void ClipInstance::getFrameRange(double &startFrame, double &endFrame) const
{
	startFrame = 1;
	endFrame = 100;
	if( auto sn = m_effect->scriptNode() )
	{
		startFrame = sn->frameStartPlug()->getValue();
		endFrame = sn->frameEndPlug()->getValue();
	}
}

const std::string &ClipInstance::getFieldOrder() const
{
	static const std::string v( kOfxImageFieldNone );
	return v;
}

bool ClipInstance::getConnected() const
{
	if( m_name == "Output" )
	{
		return true;
	}

	const Gaffer::Node *node = m_effect->node();
	if( !node )
	{
		return false;
	}

	const GafferImage::ImagePlug *plug = nullptr;
	if( m_name == "Source" )
	{
		plug = node->getChild<GafferImage::ImagePlug>( "in" );
	}
	else if( !m_plugName.empty() )
	{
		plug = node->getChild<GafferImage::ImagePlug>( m_plugName );
	}
	return plug && plug->getInput() != nullptr;
}

double ClipInstance::getUnmappedFrameRate() const
{
	return getFrameRate();
}

void ClipInstance::getUnmappedFrameRange(double &unmappedStartFrame, double &unmappedEndFrame) const
{
	getFrameRange( unmappedStartFrame, unmappedEndFrame );
}

bool ClipInstance::getContinuousSamples() const
{
	return false;
}

OfxRectD ClipInstance::getRegionOfDefinition(OfxTime time) const
{
	if( m_name == "Output" )
	{
		double projectWidth = kPalSizeXPixels;
		double projectHeight = kPalSizeYPixels;
		auto* effect = m_effect;
		if( effect )
		{
			effect->getProjectSize( projectWidth, projectHeight );
		}
		OfxRectD v;
		v.x1 = v.y1 = 0;
		v.x2 = projectWidth;
		v.y2 = projectHeight;
		return v;
	}

	// For input clips, report the mapped plug's data window at the given
	// time.
	const Gaffer::Node *node = m_effect ? m_effect->node() : nullptr;
	const GafferImage::ImagePlug *plug = nullptr;
	if( node )
	{
		if( m_name == "Source" )
		{
			plug = node->getChild<GafferImage::ImagePlug>( "in" );
		}
		else if( !m_plugName.empty() )
		{
			plug = node->getChild<GafferImage::ImagePlug>( m_plugName );
		}
	}

	if( plug && plug->getInput() )
	{
		// Scope the render-state context, if there is one, to read the data
		// window. Override the frame for temporal accesses so
		// `getRegionOfDefinition()` reports the data window at clip time rather
		// than render time.
		auto *renderState = EffectImageInstance::currentRenderState();
		if( renderState && renderState->context )
		{
			if( time == renderState->context->getFrame() )
			{
				Gaffer::Context::Scope scope( renderState->context.get() );
				Imath::Box2i dw = plug->dataWindowPlug()->getValue();
				OfxRectD v;
				v.x1 = dw.min.x;
				v.y1 = dw.min.y;
				v.x2 = dw.max.x;
				v.y2 = dw.max.y;
				return v;
			}
			else
			{
				Gaffer::Context::EditableScope edit( renderState->context.get() );
				edit.setFrame( time );
				Imath::Box2i dw = plug->dataWindowPlug()->getValue();
				OfxRectD v;
				v.x1 = dw.min.x;
				v.y1 = dw.min.y;
				v.x2 = dw.max.x;
				v.y2 = dw.max.y;
				return v;
			}
		}
		else
		{
			Imath::Box2i dw = plug->dataWindowPlug()->getValue();
			OfxRectD v;
			v.x1 = dw.min.x;
			v.y1 = dw.min.y;
			v.x2 = dw.max.x;
			v.y2 = dw.max.y;
			return v;
		}
	}

	// Fall back to the project size.
	double projectWidth = kPalSizeXPixels;
	double projectHeight = kPalSizeYPixels;
	if( m_effect )
	{
		m_effect->getProjectSize( projectWidth, projectHeight );
	}
	OfxRectD v;
	v.x1 = v.y1 = 0;
	v.x2 = projectWidth;
	v.y2 = projectHeight;
	return v;
}

// Resolve the fetch region for `getImage()`. Returns the clipped integer
// region, and true if it is valid.
static bool resolveFetchRegion(
	const ClipInstance &clip, OfxTime time, const OfxRectD *optionalBounds,
	OfxRectI &outRegion, OfxRectD &outRod
)
{
	const OfxRectD rod = clip.getRegionOfDefinition( time );
	outRod = rod;
	OfxRectD desired;

	if( optionalBounds )
	{
		desired = *optionalBounds;
	}
	else if( auto *renderState = EffectImageInstance::currentRenderState() )
	{
		auto it = renderState->clipRoIs.find( clip.getName() );
		if( it != renderState->clipRoIs.end() )
		{
			desired = it->second;
		}
		else
		{
			desired = rod;
		}
	}
	else
	{
		desired = rod;
	}

	// Clamp to the RoD with floor and ceil so a pixel is not lost at
	// negative coordinates.
	OfxRectI region;
	region.x1 = (int)std::floor( std::max( desired.x1, rod.x1 ) );
	region.y1 = (int)std::floor( std::max( desired.y1, rod.y1 ) );
	region.x2 = (int)std::ceil(  std::min( desired.x2, rod.x2 ) );
	region.y2 = (int)std::ceil(  std::min( desired.y2, rod.y2 ) );

	if( region.x1 >= region.x2 || region.y1 >= region.y2 )
	{
		return false;
	}

	outRegion = region;
	return true;
}

OFX::Host::ImageEffect::Image* ClipInstance::getImage(OfxTime time, const OfxRectD *optionalBounds)
{

	OfxRectI region;
	OfxRectD rod;
	if( !resolveFetchRegion( *this, time, optionalBounds, region, rod ) )
	{
		return nullptr;
	}

	if( m_name == "Output" )
	{
		auto *renderState = EffectImageInstance::currentRenderState();
		if( !renderState )
		{
			return nullptr;
		}

		// For the output clip, allocate the union of `optionalBounds` and
		// `renderWindow`, so the buffer covers both the plugin's request and
		// the render state's render window.
		OfxRectI imageBounds;
		if( optionalBounds )
		{
			imageBounds.x1 = std::min( (int)optionalBounds->x1, renderState->renderWindow.x1 );
			imageBounds.y1 = std::min( (int)optionalBounds->y1, renderState->renderWindow.y1 );
			imageBounds.x2 = std::max( (int)optionalBounds->x2, renderState->renderWindow.x2 );
			imageBounds.y2 = std::max( (int)optionalBounds->y2, renderState->renderWindow.y2 );
		}
		else
		{
			imageBounds.x1 = renderState->renderWindow.x1;
			imageBounds.y1 = renderState->renderWindow.y1;
			imageBounds.x2 = renderState->renderWindow.x2;
			imageBounds.y2 = renderState->renderWindow.y2;
		}

		// Reuse the existing render-state output image when the bounds match.
		if( renderState->outputImage )
		{
			OfxRectI existingBounds = renderState->outputImage->getBounds();
			if( existingBounds.x1 == imageBounds.x1 && existingBounds.y1 == imageBounds.y1 &&
			existingBounds.x2 == imageBounds.x2 && existingBounds.y2 == imageBounds.y2 )
			{
				renderState->outputImage->addReference();
				return renderState->outputImage;
			}
			renderState->outputImage->releaseReference();
			renderState->outputImage = nullptr;
		}

		renderState->outputImage = new Image( *this, time, 0, &imageBounds, &rod );
		renderState->outputImage->addReference();
		return renderState->outputImage;
	}

	// For an input clip, check the prefetched images first. They are set up
	// by the compute thread to avoid Gaffer pulls inside the render
	// callback. This applies only to the render state's frame; temporal
	// fetches fall through to the time-aware fetch below.
	auto *renderState = EffectImageInstance::currentRenderState();
	if( renderState && time == renderState->time )
	{
		auto it = renderState->prefetched.find( m_name );
		if( it != renderState->prefetched.end() )
		{
			OfxRectI bounds = it->second->getBounds();
			if( region.x1 >= bounds.x1 && region.y1 >= bounds.y1 &&
			region.x2 <= bounds.x2 && region.y2 <= bounds.y2 )
			{
				it->second->addReference();
				return it->second;
			}
		}
	}
	return m_effect->fetchInputImage( *this, time, region, rod );
}
